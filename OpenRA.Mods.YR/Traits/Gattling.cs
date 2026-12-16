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
using System.Collections.Generic;
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Support;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Spins the actor's weapons up while it aims at a target, as the original's gattlings do. A rate rises by",
		"RateUp in each tick in which an attack of the actor, or of the carrier it fires from, aims at a target, and",
		"falls by RateDown in any other tick, from zero to the last of the Stages. The stage is the number of Stages",
		"the rate has reached, not counting the last, and the actor has Condition once for each stage past the first,",
		"so the armaments of stage N require Condition == N - 1. While EliteCondition holds, EliteStages apply",
		"instead, and the rate stays what it was. Paused, the rate stays as it is; disabled, it goes back to zero.")]
	public class GattlingInfo : PausableConditionalTraitInfo, Requires<AttackBaseInfo>
	{
		[FieldLoader.Require]
		[GrantedConditionReference]
		[Desc("The condition to grant once for each stage past the first.")]
		public readonly string Condition = null;

		[Desc("How much the rate rises in a tick in which the actor aims at a target.")]
		public readonly int RateUp = 1;

		[Desc("How much the rate falls in a tick in which it doesn't.")]
		public readonly int RateDown = 1;

		[FieldLoader.Require]
		[Desc("The rate at which each stage ends, each above the one before; the last is the most the rate reaches.")]
		public readonly int[] Stages = null;

		[Desc("The stage ends while EliteCondition holds, as many as Stages. Stages apply if none are given.")]
		public readonly int[] EliteStages = Array.Empty<int>();

		[ConsumedConditionReference]
		[Desc("The condition under which EliteStages apply.")]
		public readonly BooleanExpression EliteCondition = null;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (RateUp < 0)
				throw new YamlException($"Actor type `{ai.Name}`: Gattling's RateUp must not be below zero.");

			if (RateDown < 0)
				throw new YamlException($"Actor type `{ai.Name}`: Gattling's RateDown must not be below zero.");

			var stagesReason = GattlingRate.CheckStageEnds(Stages);
			if (stagesReason != null)
				throw new YamlException($"Actor type `{ai.Name}`: Gattling's Stages are invalid: {stagesReason}");

			if (EliteStages.Length > 0)
			{
				if (EliteCondition == null)
					throw new YamlException($"Actor type `{ai.Name}`: Gattling's EliteStages need an EliteCondition.");

				if (EliteStages.Length != Stages.Length)
					throw new YamlException(
						$"Actor type `{ai.Name}`: Gattling's EliteStages must be as many as its Stages.");

				var eliteReason = GattlingRate.CheckStageEnds(EliteStages);
				if (eliteReason != null)
					throw new YamlException(
						$"Actor type `{ai.Name}`: Gattling's EliteStages are invalid: {eliteReason}");
			}
		}

		public override object Create(ActorInitializer init) { return new Gattling(this); }
	}

	public class Gattling : PausableConditionalTrait<GattlingInfo>, ITick, INotifyEnteredCargo, INotifyExitedCargo
	{
		readonly GattlingRate rate;
		readonly Stack<int> tokens = new();
		AttackBase[] attacks;
		AttackBase[] carrierAttacks;
		bool elite;

		/// <summary>The rate, which the sync check compares across players.</summary>
		[Sync]
		public int Rate => rate.Value;

		public Gattling(GattlingInfo info)
			: base(info)
		{
			rate = new GattlingRate(info.RateUp, info.RateDown, info.Stages);
		}

		/// <summary>The stage, counted from one.</summary>
		public int Stage => rate.Stage + 1;

		protected override void Created(Actor self)
		{
			attacks = self.TraitsImplementing<AttackBase>().ToArray();
			base.Created(self);
		}

		public override IEnumerable<VariableObserver> GetVariableObservers()
		{
			foreach (var observer in base.GetVariableObservers())
				yield return observer;

			if (Info.EliteCondition != null)
				yield return new VariableObserver(EliteConditionChanged, Info.EliteCondition.Variables);
		}

		void EliteConditionChanged(Actor self, IReadOnlyDictionary<string, int> conditions)
		{
			var isElite = Info.EliteCondition.Evaluate(conditions);
			if (isElite == elite)
				return;

			elite = isElite;
			var stageEnds = elite && Info.EliteStages.Length > 0 ? Info.EliteStages : Info.Stages;
			if (rate.UseStageEnds(stageEnds))
				UpdateConditions(self);
		}

		void ITick.Tick(Actor self)
		{
			if (IsTraitDisabled || IsTraitPaused)
				return;

			var aiming = AnyAiming(carrierAttacks ?? attacks);
			if (rate.Tick(aiming))
				UpdateConditions(self);
		}

		static bool AnyAiming(AttackBase[] attacks)
		{
			foreach (var attack in attacks)
				if (!attack.IsTraitDisabled && !attack.IsTraitPaused && attack.IsAiming)
					return true;

			return false;
		}

		void INotifyEnteredCargo.OnEnteredCargo(Actor self, Actor cargo)
		{
			carrierAttacks = cargo.TraitsImplementing<AttackGarrisoned>().ToArray<AttackBase>();
		}

		void INotifyExitedCargo.OnExitedCargo(Actor self, Actor cargo)
		{
			carrierAttacks = null;
		}

		protected override void TraitDisabled(Actor self)
		{
			if (rate.Reset())
				UpdateConditions(self);
		}

		void UpdateConditions(Actor self)
		{
			while (tokens.Count < rate.Stage)
				tokens.Push(self.GrantCondition(Info.Condition));

			while (tokens.Count > rate.Stage)
				self.RevokeCondition(tokens.Pop());
		}
	}
}
