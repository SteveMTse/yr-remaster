#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of
 * the License, or (at your option) any later version. For more
 * information, see COPYING.
 */
#endregion

using System;
using System.Linq;
using OpenRA.Mods.Common.Pathfinder;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Makes the slaves that gather ore for this actor, lets them out and takes them back in, seeks ore for them and",
		"hands them over when the actor deploys or undeploys, as docs/design/slave-miner.md describes. Its slaves need the",
		"SlaveChild, Harvester and Mobile traits; the actor needs a SlaveDock and a Refinery, Transforms into its other",
		"form, which is a slave miner too, to deploy, undeploy or seek ore, and Mobile to seek ore while it carries its",
		"slaves.")]
	public class SlaveMinerParentInfo : BaseSpawnerParentInfo
	{
		[Desc("How long a slave waits after it unloads before it goes out again, in ticks.")]
		public readonly int ReloadDelay = 0;

		[Desc("How near a slave must come to the actor to unload there or be taken in.")]
		public readonly WDist DockRange = WDist.FromCells(2);

		[Desc("Whether the slaves ride inside while the actor moves, and come out only while it stands idle with ore in",
			"their reach. Otherwise they are always out.")]
		public readonly bool CarriesSlaves = false;

		[Desc("How far an idle actor that carries its slaves looks for ore to deploy by, in cells.")]
		public readonly int LongScan = 0;

		[Desc("How far a deployed actor looks for ore to move up to, in cells.")]
		public readonly int ShortScan = 0;

		[Desc("How far, in cells, the nearest ore within ShortScan must lie before a deployed actor moves up to it.")]
		public readonly int ScanCorrection = 0;

		[Desc("How long an actor that carries its slaves stands idle before it seeks ore, and how often a deployed one",
			"takes stock, in ticks: it leaves when its slaves found no ore over the whole delay. 0 for an actor that doesn't seek.")]
		public readonly int KickDelay = 0;

		/// <summary>The resource types the slaves gather, from their Harvester.</summary>
		public string[] SlaveResources { get; private set; }

		/// <summary>How far the slaves look for ore around the actor, in cells, from their Harvester.</summary>
		public int SlaveScan { get; private set; }

		/// <summary>The locomotor the slaves walk with, from their Mobile.</summary>
		public string SlaveLocomotor { get; private set; }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (ReloadDelay < 0)
				throw new YamlException($"{ai.Name}: {nameof(ReloadDelay)} must not be negative.");

			if (LongScan < 0)
				throw new YamlException($"{ai.Name}: {nameof(LongScan)} must not be negative.");

			if (ShortScan < 0)
				throw new YamlException($"{ai.Name}: {nameof(ShortScan)} must not be negative.");

			if (ScanCorrection < 0)
				throw new YamlException($"{ai.Name}: {nameof(ScanCorrection)} must not be negative.");

			if (KickDelay < 0)
				throw new YamlException($"{ai.Name}: {nameof(KickDelay)} must not be negative.");

			if (DockRange < WDist.Zero)
				throw new YamlException($"{ai.Name}: {nameof(DockRange)} must not be negative.");

			// The dock requires this trait, so this one can't require the dock back: the engine would find no order to make
			// them in.
			if (!ai.HasTraitInfo<SlaveDockInfo>())
				throw new YamlException($"{ai.Name}: a slave miner needs a SlaveDock for its slaves to unload at.");

			if (Actors.Length == 0)
				throw new YamlException($"{ai.Name}: {nameof(Actors)} must name at least one slave.");

			foreach (var name in Actors)
			{
				if (!rules.Actors.TryGetValue(name.ToLowerInvariant(), out var slave))
					throw new YamlException($"{ai.Name}: the slave {name} isn't an actor.");

				if (!slave.HasTraitInfo<SlaveChildInfo>() || !slave.HasTraitInfo<HarvesterInfo>() || !slave.HasTraitInfo<MobileInfo>())
					throw new YamlException($"{ai.Name}: the slave {name} needs the SlaveChild, Harvester and Mobile traits.");
			}

			// The searches and the let-out read one slave's harvester and locomotor for every place, so every place holds
			// the same kind of slave, as the original's one slave type per miner gives.
			for (var i = 1; i < Actors.Length; i++)
				if (!string.Equals(Actors[i], Actors[0], StringComparison.OrdinalIgnoreCase))
					throw new YamlException($"{ai.Name}: every place must hold the same kind of slave, {Actors[0]}.");

			// The actor's slaves go over to the actor it transforms into, which needs places of its own for them; a seek
			// deploys or undeploys the actor, and the one that carries its slaves drives to the ore first.
			var transforms = ai.TraitInfoOrDefault<TransformsInfo>();
			if (transforms != null
				&& !(rules.Actors.TryGetValue(transforms.IntoActor, out var other) && other.HasTraitInfo<SlaveMinerParentInfo>()))
				throw new YamlException(
					$"{ai.Name}: a slave miner transforms only into another slave miner, which {transforms.IntoActor} isn't.");

			if (KickDelay > 0 && transforms == null)
				throw new YamlException($"{ai.Name}: a slave miner that seeks ore needs Transforms, or a {nameof(KickDelay)} of 0.");

			if (KickDelay > 0 && CarriesSlaves && !ai.HasTraitInfo<MobileInfo>())
				throw new YamlException($"{ai.Name}: a slave miner that carries its slaves and seeks ore needs Mobile to drive to it.");

			var slaveInfo = rules.Actors[Actors[0].ToLowerInvariant()];
			var harvester = slaveInfo.TraitInfo<HarvesterInfo>();
			SlaveResources = harvester.Resources;
			SlaveScan = harvester.SearchFromProcRadius;
			SlaveLocomotor = slaveInfo.TraitInfo<MobileInfo>().Locomotor;
		}

		public override object Create(ActorInitializer init) { return new SlaveMinerParent(init, this); }
	}

	public class SlaveMinerParent : BaseSpawnerParent, ITick, INotifyMoving, INotifySold, INotifyCashTransfer,
		ITransformActorInitModifier
	{
		// How far from its centre the actor looks for a free cell to put a slave out on: beyond any footprint a miner has.
		const int LetOutRadius = 8;

		// How long the actor waits, once a slave found nowhere to come out, before it tries again: about a second, as what
		// hems a miner in is mostly units, which move on, and each try checks a path to every cell near it.
		const int LetOutRetryDelay = 25;

		readonly Actor self;
		readonly SlaveMinerParentInfo info;

		// The slaves of the actor this one transformed from, linked in Created; null for a new miner.
		readonly Actor[] handedOver;

		// Whether its seek, rather than a player or a script, brought this deployed form down.
		readonly bool broughtDownBySeek;

		// For each place: the ticks until it is filled again while it is empty, 0 while it holds a slave; whether its
		// slave rides inside, out of the world; whether its slave found no ore when it last looked.
		readonly int[] respawnTicks;
		readonly bool[] inside;
		readonly bool[] lacksOre;

		Transforms transforms;
		IMove move;
		IPathFinder pathFinder;
		SlaveMinerOre ore;
		SlaveMinerSeeking seeking;

		// What the actor deploys into when it carries its slaves and that is a building: it lets no slave out where the
		// building would stand, and seeks ore where the building can stand and its slaves would find ore.
		ActorInfo deployedInfo;
		BuildingInfo deployedBuilding;
		SlaveMinerDeploySite deploySite;

		// The cells the deployed form stands on, which it hands the riding form as the cells it left.
		CPos[] footprint;

		// The cells of the deployed forms that the miner left to seek ore since its slaves last found ore, in this actor or
		// those it was made from, or null; its seeking never deploys on one of them. A site is judged by the ore around it,
		// which the slaves may still fail to reach, as when walls shut it off or others' slaves have claimed it, so a miner
		// that left for want of ore would deploy where it stood again, or go back and forth between two such sites. The
		// cells are kept until a slave finds ore rather than until the actor moves, since Mobile reports a move on the
		// first tick of an actor made on a cell, as a transform makes this one, before any move has begun.
		CPos[] leftSites;

		// Built once, so that the searches allocate no delegate.
		Func<CPos, bool> isNotUnderActor;
		Func<CPos, bool> isStaySite;
		Func<CPos, int> withinLongScan;
		Func<CPos, bool> isBeyondFootprint;
		Func<int?> nearestOreDistance;

		// The nearest site where the deployed form would only gather that the seek under way has passed, or null.
		CPos? nearestGatherSite;

		bool moving;
		bool wasIdle;
		bool launchPending;
		bool seekPending;
		bool undeploying;
		bool undeployingToSeek;
		bool deployingAtSeekSite;
		bool freed;

		// The ticks before the actor lets slaves out again, once one found nowhere to come out.
		int letOutWait;

		public SlaveMinerParent(ActorInitializer init, SlaveMinerParentInfo info)
			: base(init, info)
		{
			self = init.Self;
			this.info = info;
			handedOver = init.GetOrDefault<SlavesInit>(info)?.Value;
			respawnTicks = new int[info.Actors.Length];
			inside = new bool[info.Actors.Length];
			lacksOre = new bool[info.Actors.Length];
			leftSites = init.GetOrDefault<LeftSitesInit>()?.Value;
			seekPending = info.CarriesSlaves && init.Contains<SeekOreInit>();
			broughtDownBySeek = !info.CarriesSlaves && init.Contains<SeekSiteInit>();
		}

		// The counts and flags decide when slaves are made, let out, taken in and freed, and when the actor seeks ore.
		[Sync]
		public int StateHash
		{
			get
			{
				var hash = 0;
				for (var i = 0; i < respawnTicks.Length; i++)
					hash = hash * 31 + respawnTicks[i];

				for (var i = 0; i < inside.Length; i++)
					hash = hash * 31 + (inside[i] ? 1 : 0);

				for (var i = 0; i < lacksOre.Length; i++)
					hash = hash * 31 + (lacksOre[i] ? 1 : 0);

				hash = hash * 31 + (moving ? 1 : 0);
				hash = hash * 31 + (wasIdle ? 1 : 0);
				hash = hash * 31 + (launchPending ? 1 : 0);
				hash = hash * 31 + (seekPending ? 1 : 0);
				hash = hash * 31 + (leftSites?.Length ?? 0);
				if (leftSites != null)
					for (var i = 0; i < leftSites.Length; i++)
						hash = hash * 31 + leftSites[i].Bits;

				hash = hash * 31 + (undeploying ? 1 : 0);
				hash = hash * 31 + (undeployingToSeek ? 1 : 0);
				hash = hash * 31 + (deployingAtSeekSite ? 1 : 0);
				hash = hash * 31 + (freed ? 1 : 0);
				hash = hash * 31 + letOutWait;

				return hash * 31 + (seeking?.Hash ?? 0);
			}
		}

		/// <summary>How near a slave must come to unload here or be taken in.</summary>
		public WDist DockRange => info.DockRange;

		/// <summary>How long a slave waits after it unloads before it goes out again.</summary>
		public int ReloadDelay => info.ReloadDelay;

		/// <summary>
		/// Whether the actor calls its slaves in now: it carries them and is moving, or stands where every slave it has out
		/// found no ore; or it is deployed and about to undeploy. Never while the trait is disabled, as a chrono beam's hold
		/// disables it: a held unit loads nothing (D-052). A slave that is out runs
		/// <see cref="Activities.ReturnToSlaveMiner"/> while it does.
		/// </summary>
		public bool IsCallingSlavesIn => !IsTraitDisabled && (info.CarriesSlaves ? moving || SlavesLackOre() : undeploying);

		/// <summary>
		/// Whether <paramref name="slave"/> is within <see cref="DockRange"/>, measured as the engine's move within range
		/// measures it, so that a slave such a move has brought in range is in range.
		/// </summary>
		public bool IsWithinDockRange(Actor slave)
		{
			return Target.FromActor(self).IsInRange(slave.CenterPosition, info.DockRange);
		}

		/// <summary>The actor's slaves now, inside it or out, for scripts and tests: it allocates.</summary>
		public Actor[] Slaves()
		{
			return ChildEntries.Where(e => e.IsValid).Select(e => e.Actor).ToArray();
		}

		/// <summary>Whether <paramref name="slave"/> is one of this actor's slaves now.</summary>
		public bool IsOwnSlave(Actor slave)
		{
			return IndexOf(slave) >= 0;
		}

		/// <summary>Takes <paramref name="slave"/> in, out of the world, and cancels its activities.</summary>
		public void TakeIn(Actor self, Actor slave)
		{
			var i = IndexOf(slave);
			if (i < 0 || inside[i])
				return;

			inside[i] = true;
			lacksOre[i] = false;
			slave.CancelActivity();

			self.World.AddFrameEndTask(w =>
			{
				// A transform earlier in the tick may have handed the slave to the other form, which found it out and counts
				// it so: it stays out and goes back to work for that form.
				if (slave.IsDead || !slave.IsInWorld || slave.Trait<SlaveChild>().Parent != self)
					return;

				w.Remove(slave);
			});
		}

		/// <summary>
		/// Forgets <paramref name="slave"/>, which leaves the actor for good, as when it changes hands alone: its place is
		/// filled again after RespawnTicks.
		/// </summary>
		public void Release(Actor self, Actor slave)
		{
			var i = IndexOf(slave);
			if (i < 0)
				return;

			ChildEntries[i].Actor = null;
			ChildEntries[i].SpawnerChild = null;
			inside[i] = false;
			lacksOre[i] = false;
		}

		/// <summary>Records that <paramref name="slave"/> looked for ore and found none, or found some.</summary>
		public void ReportSearch(Actor slave, bool foundOre)
		{
			var i = IndexOf(slave);
			if (i < 0)
				return;

			lacksOre[i] = !foundOre;

			// Where the slaves find ore, the miner hasn't lost its way, and the sites it left may be worth deploying on again.
			if (foundOre)
				leftSites = null;
		}

		protected override void Created(Actor self)
		{
			base.Created(self);

			transforms = self.TraitOrDefault<Transforms>();
			move = self.TraitOrDefault<IMove>();
			pathFinder = self.World.WorldActor.Trait<IPathFinder>();
			ore = new SlaveMinerOre(self.World, info);

			if (info.CarriesSlaves)
				isNotUnderActor = cell => cell != self.Location;

			if (transforms != null && info.CarriesSlaves)
			{
				deployedInfo = self.World.Map.Rules.Actors[transforms.Info.IntoActor];
				deployedBuilding = deployedInfo.TraitInfoOrDefault<BuildingInfo>();
			}

			// The rules refuse an actor that seeks without Transforms, or that carries its slaves and seeks without Mobile.
			if (info.KickDelay > 0)
			{
				if (info.CarriesSlaves)
				{
					// Only the deployed form takes stock.
					seeking = new SlaveMinerSeeking(info.KickDelay, null);

					var offset = transforms.Info.Offset;
					var longScanSquared = info.LongScan * info.LongScan;
					deploySite = new SlaveMinerDeploySite(self.World, deployedBuilding, deployedInfo.TraitInfo<SlaveMinerParentInfo>());
					isStaySite = cell => IsStaySite(cell, offset);
					withinLongScan = cell => (cell - self.Location).LengthSquared > longScanSquared ? PathGraph.PathCostForInvalidPath : 0;
				}
				else
				{
					// No slave can reach the ore under the actor itself, so that ore must never hold it in place.
					footprint = self.OccupiesSpace.OccupiedCells().Select(c => c.Cell).ToArray();
					isBeyondFootprint = cell => Array.IndexOf(footprint, cell) < 0;
					nearestOreDistance = NearestOreDistance;

					// A form that its seek brought down where it would move up at once never moves up, or it would go back and
					// forth while the ore lasts; it stays while its slaves find ore. One that a player, a script or a map brought
					// down keeps its move-up rules, and isn't measured here: a map makes its actors before the path finder can answer.
					var stockTaking = SlaveMinerStockTaking.ForDeployedForm(info.ShortScan, info.ScanCorrection, broughtDownBySeek,
						nearestOreDistance);

					seeking = new SlaveMinerSeeking(info.KickDelay, stockTaking);
				}
			}

			if (handedOver == null)
			{
				var initialCount = info.InitialActorCount == -1 ? info.Actors.Length : info.InitialActorCount;
				for (var i = 0; i < initialCount; i++)
					Replenish(self, ChildEntries[i]);

				return;
			}

			var places = Math.Min(ChildEntries.Length, handedOver.Length);
			for (var i = 0; i < places; i++)
			{
				var slave = handedOver[i];
				InitializeChildEntry(slave, ChildEntries[i]);
				ChildEntries[i].SpawnerChild.LinkParent(slave, self, this);
				inside[i] = !slave.IsInWorld;
			}

			// A form with fewer places than the other frees the slaves it has no place for.
			for (var i = places; i < handedOver.Length; i++)
			{
				var slave = handedOver[i];
				if (!slave.IsInWorld)
					SpawnIntoWorld(self, slave, self.CenterPosition);

				slave.Trait<SlaveChild>().Free(slave, self.Owner);
			}
		}

		/// <summary>
		/// Puts <paramref name="child"/> out at the end of the tick on the free cell nearest the actor that it could walk
		/// back from, off the cells its deployed form would stand on, walking there from <paramref name="centerPosition"/>.
		/// With no such cell, a slave the actor lets out stays inside, and one it frees comes out on the actor's own cell,
		/// or dies where it couldn't stand there.
		/// </summary>
		public override void SpawnIntoWorld(Actor self, Actor child, WPos centerPosition)
		{
			// The base only moves a child to where it is drawn, which suits an aircraft but leaves a soldier on the cell it
			// last stood on, so a slave is put on a cell of its own as a transport puts out a passenger. The cell is chosen
			// at the end of the tick, once the slaves put out before it stand on theirs. The base gives up when the actor
			// has died, which would leave a slave let out as its miner dies out of the world for good: it gives up instead
			// when the slave has gone over to another miner, as to the actor this one transformed into, which then counts
			// it inside.
			self.World.AddFrameEndTask(w =>
			{
				if (child.IsDead || child.IsInWorld)
					return;

				var parent = child.Trait<SlaveChild>().Parent;
				if (parent != null && parent != self)
					return;

				// The engine moves only idle units out of a deploying actor's way, and a slave is never idle, so one standing
				// where the deployed form would go would stop the actor deploying.
				var deployCells = deployedBuilding != null && !self.IsDead
					? deployedBuilding.Tiles(self.Location + transforms.Info.Offset).ToArray()
					: null;

				var positionable = child.Trait<IPositionable>();
				var origin = w.Map.CellContaining(centerPosition);
				var cell = origin;
				var subCell = SubCell.Invalid;
				foreach (var candidate in w.Map.FindTilesInCircle(origin, LetOutRadius))
				{
					if (deployCells != null && Array.IndexOf(deployCells, candidate) >= 0)
						continue;

					// A slave put out across water or a cliff could never walk back.
					if (!pathFinder.PathExistsForLocomotor(ore.Locomotor, origin, candidate))
						continue;

					var free = positionable.GetAvailableSubCell(candidate);
					if (free != SubCell.Invalid)
					{
						cell = candidate;
						subCell = free;
						break;
					}
				}

				if (subCell == SubCell.Invalid)
				{
					// A slave the actor lets out stays inside, counted as having found no ore, so that a deployed actor hemmed
					// in leaves to seek ore; the actor tries again after a while.
					if (parent == self)
					{
						var i = IndexOf(child);
						if (i >= 0)
						{
							inside[i] = true;
							lacksOre[i] = true;
						}

						letOutWait = LetOutRetryDelay;
						return;
					}

					// A miner that a tractor beam drops out at sea takes its slaves down with it.
					if (!positionable.CanEnterCell(origin, self, BlockedByActor.None))
					{
						child.Kill(self);
						return;
					}

					subCell = SubCell.Any;
				}

				positionable.SetPosition(child, cell, subCell);
				positionable.SetCenterPosition(child, centerPosition);
				child.QueueActivity(child.Trait<IMove>().ReturnToCell(child));
				w.Add(child);
			});
		}

		public override void Replenish(Actor self, BaseSpawnerChildEntry entry)
		{
			base.Replenish(self, entry);

			var i = Array.IndexOf(ChildEntries, entry);
			if (i >= 0)
			{
				inside[i] = true;
				lacksOre[i] = false;
			}

			// A slave made here starts inside the actor and waits for it to stand by ore.
			launchPending = true;
		}

		void ITick.Tick(Actor self)
		{
			if (freed || IsTraitDisabled)
				return;

			var idle = self.IsIdle;
			if (idle && !wasIdle)
				launchPending = true;

			// An actor that is still here and idle after it began an undeploy to seek ore didn't transform, as when a Stop
			// order cancelled it, so a later undeploy is the player's and doesn't seek at once. The check waits for the tick's
			// end, since a transform without a make animation ends its activity in the tick but makes the new actor only then.
			if (idle && undeployingToSeek)
				self.World.AddFrameEndTask(_ =>
				{
					if (!self.WillDispose && self.IsIdle)
						undeployingToSeek = false;
				});

			wasIdle = idle;
			if (letOutWait > 0)
				letOutWait--;

			TickRespawns(self);
			TickSeeking(self, idle);

			// A seek may just have set the actor moving, and a slave let out now would only be called back in.
			TickLaunches(self, self.IsIdle);
		}

		void TickRespawns(Actor self)
		{
			for (var i = 0; i < ChildEntries.Length; i++)
			{
				var entry = ChildEntries[i];
				if (entry.IsValid)
				{
					// A place filled some other way must not keep an old countdown.
					respawnTicks[i] = 0;
					continue;
				}

				if (info.NoRegeneration)
					continue;

				if (respawnTicks[i] == 0)
					respawnTicks[i] = Math.Max(info.RespawnTicks, 1);
				else if (--respawnTicks[i] == 0)
					Replenish(self, entry);
			}
		}

		void TickLaunches(Actor self, bool idle)
		{
			if (undeploying || moving || !idle || letOutWait > 0)
				return;

			// The riding form lets its slaves out only by ore, and looks only when something has changed: it came to
			// rest, it stopped or it made a slave. The ore under it doesn't count: a slave could reach that ore only by
			// nudging the riding form aside, and ClaimsResourcesUnder keeps the slaves off that cell. The deployed form
			// always lets them out.
			if (info.CarriesSlaves)
			{
				if (!launchPending)
					return;

				launchPending = false;
				if (!AnySlave(true) || !ore.TryFindNearest(CenterCell(), info.SlaveScan, isNotUnderActor, out _, out _))
					return;
			}

			for (var i = 0; i < ChildEntries.Length; i++)
			{
				var entry = ChildEntries[i];
				if (!entry.IsValid || !inside[i])
					continue;

				inside[i] = false;
				lacksOre[i] = false;
				SpawnIntoWorld(self, entry.Actor, self.CenterPosition);
			}
		}

		void TickSeeking(Actor self, bool idle)
		{
			if (seeking == null)
				return;

			// Each form is an actor of its own, so the rule says which of them this one is.
			if (info.CarriesSlaves)
			{
				if (seekPending)
				{
					seekPending = false;
					Seek(self);
				}
				else if (seeking.TickUndeployed(idle))
					Seek(self);

				return;
			}

			if (undeploying)
			{
				// The slaves ride inside the actor it turns back into, so they must all be in first.
				if (AnySlave(false))
					return;

				undeploying = false;

				// Transforms answers a transform it can't make with the player's cannot-deploy notification, which a move
				// no one ordered must not raise.
				if (!transforms.CanDeploy())
					return;

				undeployingToSeek = true;
				transforms.DeployTransform(false);
				return;
			}

			if (idle && seeking.TickDeployed(SlavesLackOre(), nearestOreDistance) != DeployedMinerStep.Stay)
				undeploying = true;
		}

		// Ore off the sites left that the actor may deploy over, as Transforms decides whether it may deploy where it
		// stands, but for any cell.
		bool IsSite(CPos cell, CVec offset)
		{
			return ore.HoldsOre(cell)
				&& (leftSites == null || Array.IndexOf(leftSites, cell) < 0)
				&& (deployedBuilding == null || self.World.CanPlaceBuilding(cell + offset, deployedInfo, deployedBuilding, self));
		}

		void Seek(Actor self)
		{
			// A site where the deployed form would stay comes first. Where there is none, as among sparse ore, the nearest
			// where its slaves would still find ore keeps them gathering. The search is by path, as a harvester's for its
			// ore, so that ore the actor can't reach never draws it.
			nearestGatherSite = null;
			var path = pathFinder.FindPathToTargetCellByPredicate(
				self, new[] { self.Location }, isStaySite, BlockedByActor.Stationary, withinLongScan);

			CPos cell;
			if (path.Count > 0)
				cell = path[0];
			else if (nearestGatherSite != null)
				cell = nearestGatherSite.Value;
			else
				return;

			// A move that stops short, as when others have come to stand on the cell, leaves the actor undeployed there, to
			// seek again, and an order queued behind the seek takes over from it.
			self.QueueActivity(false, move.MoveTo(cell));
			self.QueueActivity(new DeployAtSeekSite(cell, transforms, this));
		}

		/// <summary>
		/// Marks whether the deploy under way is the one the seek's <see cref="DeployAtSeekSite"/> runs, which tells the
		/// deployed form that its seek brought it down.
		/// </summary>
		internal void MarkSeekDeploy(bool isSeekDeploy)
		{
			deployingAtSeekSite = isSeekDeploy;
		}

		// Whether the deployed form would stay on a site at the cell. The search is a forward one, which asks this of each
		// cell once, as it takes the cell off its queue, cheapest by path cost first (a reverse search asks it of the cells
		// it adds too), so the first cell it passes where the deployed form would only gather is the cheapest such, as a
		// search for one would find.
		bool IsStaySite(CPos cell, CVec offset)
		{
			if (!IsSite(cell, offset))
				return false;

			var use = deploySite.Judge(cell + offset);
			if (use == DeploySiteUse.GatherOnly && nearestGatherSite == null)
				nearestGatherSite = cell;

			return use == DeploySiteUse.Stay;
		}

		int? NearestOreDistance()
		{
			if (ore.TryFindNearest(CenterCell(), info.ShortScan, isBeyondFootprint, out _, out var distance))
				return distance;

			return null;
		}

		// Whether there is a slave out, or one that found nowhere to come out, and every such slave found no ore. The others
		// inside wait to go out, and haven't looked.
		bool SlavesLackOre()
		{
			var any = false;
			for (var i = 0; i < ChildEntries.Length; i++)
			{
				if (!ChildEntries[i].IsValid || (inside[i] && !lacksOre[i]))
					continue;

				any = true;
				if (!lacksOre[i])
					return false;
			}

			return any;
		}

		bool AnySlave(bool riding)
		{
			for (var i = 0; i < ChildEntries.Length; i++)
				if (ChildEntries[i].IsValid && inside[i] == riding)
					return true;

			return false;
		}

		int IndexOf(Actor slave)
		{
			for (var i = 0; i < ChildEntries.Length; i++)
				if (ChildEntries[i].IsValid && ChildEntries[i].Actor == slave)
					return i;

			return -1;
		}

		CPos CenterCell()
		{
			// A building's Location is the cell of its top-left corner, so the actor's centre is what the searches use.
			return self.World.Map.CellContaining(self.CenterPosition);
		}

		void FreeSlaves(Actor self, Player newOwner)
		{
			freed = true;

			for (var i = 0; i < ChildEntries.Length; i++)
			{
				var entry = ChildEntries[i];
				if (!entry.IsValid)
					continue;

				// A slave let out earlier this tick comes out at the end of it already.
				var slave = entry.Actor;
				if (inside[i])
					SpawnIntoWorld(self, slave, self.CenterPosition);

				((SlaveChild)entry.SpawnerChild).Free(slave, newOwner);
				entry.Actor = null;
				entry.SpawnerChild = null;
				inside[i] = false;
			}
		}

		void INotifyMoving.MovementTypeChanged(Actor self, MovementType type)
		{
			var now = type.HasMovementType(MovementType.Horizontal);
			if (now == moving)
				return;

			moving = now;
			if (!now)
				launchPending = true;
		}

		void INotifySold.Selling(Actor self)
		{
			FreeSlaves(self, self.Owner);
		}

		void INotifySold.Sold(Actor self) { }

		void INotifyCashTransfer.OnAcceptingCash(Actor self, Actor donor) { }

		void INotifyCashTransfer.OnDeliveringCash(Actor self, Actor acceptor)
		{
			// The actor is paid for and disposed of next, as a grinder takes it in, which would dispose of its slaves with
			// it: they go free to its owner instead, as a sold one's do.
			FreeSlaves(self, self.Owner);
		}

		void ITransformActorInitModifier.ModifyTransformActorInit(Actor self, TypeDictionary init)
		{
			var count = 0;
			for (var i = 0; i < ChildEntries.Length; i++)
				if (ChildEntries[i].IsValid)
					count++;

			var slaves = new Actor[count];
			var n = 0;
			for (var i = 0; i < ChildEntries.Length; i++)
			{
				var entry = ChildEntries[i];
				if (entry.IsValid)
					slaves[n++] = entry.Actor;

				// The actor it transforms into takes the slaves over through SlavesInit, so the base's Disposing must
				// leave them alone.
				entry.Actor = null;
				entry.SpawnerChild = null;
			}

			init.Add(new SlavesInit(info, slaves));

			// The sites left go on with the miner through every transform, whoever ordered it. A deployed form that leaves to
			// seek ore adds its own cells, and the form it undeploys into seeks at once; a deploy at the site the seek chose
			// tells the deployed form that the seek brought it down.
			if (undeployingToSeek)
			{
				init.Add(new LeftSitesInit(leftSites == null ? footprint : footprint.Concat(leftSites).ToArray()));
				init.Add(new SeekOreInit());
			}
			else if (leftSites != null)
				init.Add(new LeftSitesInit(leftSites));

			if (deployingAtSeekSite)
				init.Add(new SeekSiteInit());
		}

		protected override void Killed(Actor self, AttackInfo e)
		{
			// Replaces the base's handling, which disposes of the children as the rules say: slaves go free, those inside
			// are put out at the wreck first, and a death no player caused frees them to the neutral player.
			Player newOwner;
			if (e.Attacker != null && e.Attacker != self && !e.Attacker.Owner.NonCombatant)
				newOwner = e.Attacker.Owner;
			else
				newOwner = self.World.Players.FirstOrDefault(p => p.InternalName == "Neutral") ?? self.Owner;

			FreeSlaves(self, newOwner);
		}
	}

	/// <summary>The slaves a slave miner hands to the actor it deploys or undeploys into.</summary>
	public class SlavesInit : ValueActorInit<Actor[]>, ISuppressInitExport
	{
		public SlavesInit(TraitInfo info, Actor[] value)
			: base(info, value) { }
	}

	/// <summary>
	/// Holds the cells of the deployed forms a slave miner left to seek ore since its slaves last found ore, on which its
	/// seeking never deploys: they go on with the miner through every transform.
	/// </summary>
	public class LeftSitesInit : ValueActorInit<CPos[]>, ISingleInstanceInit, ISuppressInitExport
	{
		public LeftSitesInit(CPos[] value)
			: base(value) { }
	}

	/// <summary>
	/// Marks the form that carries a slave miner's slaves when its deployed form undeployed into it to seek ore: it seeks
	/// at once, without the idle wait.
	/// </summary>
	public class SeekOreInit : RuntimeFlagInit, ISingleInstanceInit { }

	/// <summary>
	/// Marks the deployed form that a slave miner's seek brought down at the site it chose: where it would move up at
	/// once, it never moves up.
	/// </summary>
	public class SeekSiteInit : RuntimeFlagInit, ISingleInstanceInit { }
}
