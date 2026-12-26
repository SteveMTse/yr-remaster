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

using System.Collections.Generic;
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>
	/// The cells of the moves an actor was given, the first not queued and the others queued after it, and whether a
	/// click on the first has closed them into a loop (docs/design/original-commands.md).
	/// </summary>
	public sealed class WaypointPath
	{
		readonly List<CPos> cells = new();

		public IReadOnlyList<CPos> Cells => cells;

		public bool IsLoop { get; private set; }

		/// <summary>
		/// Takes in a move to the cell: one that begins a path, as one not queued or one queued after the actor has
		/// finished its last, or one that goes on the path.
		/// </summary>
		public void Moved(CPos cell, bool begins)
		{
			if (begins)
				Forget();
			else if (IsLoop)
				return;

			cells.Add(cell);
		}

		/// <summary>Whether a queued click on the cell would close the path into a loop: the path's first cell, with at least one after it.</summary>
		public bool Closes(CPos cell, bool queued)
		{
			return queued && !IsLoop && cells.Count >= 2 && cells[0] == cell;
		}

		public void Close()
		{
			IsLoop = cells.Count >= 2;
		}

		/// <summary>Forgets the path, for an order that isn't a move along it.</summary>
		public void Forget()
		{
			cells.Clear();
			IsLoop = false;
		}
	}

	[Desc("The original's waypoint loops: in waypoint mode, a click on the first cell of an actor's path of queued moves",
		"closes the path, and the actor goes round it until it is given another order.")]
	public class WaypointLoopInfo : TraitInfo, Requires<MobileInfo>
	{
		[Desc("The cursor over the first cell of a path that a click would close.")]
		[CursorReference]
		public readonly string Cursor = "move";

		public override object Create(ActorInitializer init) { return new WaypointLoop(this); }
	}

	public class WaypointLoop : INotifyCreated, IIssueOrder, IResolveOrder, INotifyBecomingIdle, INotifyIdle,
		INotifyOwnerChanged, INotifyRemovedFromWorld, ISync
	{
		public const string OrderName = "LoopWaypoints";

		// The ticks before a loop whose moves all ended at once, as for a unit that can't move, gives them again.
		const int RetryTicks = 25;

		readonly WaypointLoopInfo info;
		readonly WaypointPath path = new();
		RejectsOrders[] rejects;
		int nextLapTick;

		// Whether the actor has fallen idle since its last move: its path has run out, so a queued click begins another.
		// Mobile, which this trait requires, resolves a move before it does, so the actor is never idle by then.
		bool pathRanOut = true;

		// The loop gives the moves again through the engine's own order, which this trait must not take for a new path.
		bool moving;

		public WaypointLoop(WaypointLoopInfo info)
		{
			this.info = info;
		}

		[Sync]
		public bool IsLooping => path.IsLoop;

		void INotifyCreated.Created(Actor self)
		{
			rejects = self.TraitsImplementing<RejectsOrders>().ToArray();
		}

		// The loop gives moves on its own, so it holds back while the actor refuses them, as a berserk one does.
		bool TakesMoves => OrderRefusal.Accepts(rejects, "Move");

		public IReadOnlyList<CPos> Cells => path.Cells;

		IEnumerable<IOrderTargeter> IIssueOrder.Orders
		{
			get { yield return new LoopTargeter(this); }
		}

		Order IIssueOrder.IssueOrder(Actor self, IOrderTargeter order, in Target target, bool queued)
		{
			return order.OrderID == OrderName ? new Order(OrderName, self, target, true) : null;
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (moving)
				return;

			if (order.OrderString == OrderName)
				path.Close();
			else if (order.OrderString == "Move")
			{
				if (order.Target.Type == TargetType.Invalid)
					return;

				// A queued click once the last path has run out begins a path too: only the waypoints clicked from now on
				// are the one that a click on the first would close.
				var cell = self.World.Map.Clamp(self.World.Map.CellContaining(order.Target.CenterPosition));
				path.Moved(cell, !order.Queued || (pathRanOut && !path.IsLoop));
				pathRanOut = false;
			}
			else if (!order.Queued && order.OrderString != "SetUnitStance")
				path.Forget();
		}

		void INotifyBecomingIdle.OnBecomingIdle(Actor self)
		{
			pathRanOut = true;
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			if (!path.IsLoop || self.World.WorldTick < nextLapTick || !TakesMoves)
				return;

			nextLapTick = self.World.WorldTick + RetryTicks;
			moving = true;
			foreach (var cell in path.Cells)
				self.ResolveOrder(new Order("Move", self, Target.FromCell(self.World, cell), true));

			moving = false;
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			path.Forget();
		}

		// A unit that enters a transport or a building comes out somewhere else, with its path over.
		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			path.Forget();
		}

		sealed class LoopTargeter : IOrderTargeter
		{
			readonly WaypointLoop loop;

			public LoopTargeter(WaypointLoop loop)
			{
				this.loop = loop;
			}

			public string OrderID => OrderName;

			// Above the engine's move, which a click on the same cell would give otherwise.
			public int OrderPriority => 5;

			public bool IsQueued => true;

			public bool CanTarget(Actor self, in Target target, ref TargetModifiers modifiers, ref string cursor)
			{
				if (target.Type != TargetType.Terrain || !loop.TakesMoves)
					return false;

				var cell = self.World.Map.Clamp(self.World.Map.CellContaining(target.CenterPosition));
				if (!loop.path.Closes(cell, modifiers.HasModifier(TargetModifiers.ForceQueue)))
					return false;

				cursor = loop.info.Cursor;
				return true;
			}

			// As the engine's move: a click on a cell where an actor stands selects it, unless the move is forced.
			public bool TargetOverridesSelection(Actor self, in Target target, List<Actor> actorsAt, CPos xy, TargetModifiers modifiers)
			{
				return modifiers.HasModifier(TargetModifiers.ForceMove);
			}
		}
	}
}
