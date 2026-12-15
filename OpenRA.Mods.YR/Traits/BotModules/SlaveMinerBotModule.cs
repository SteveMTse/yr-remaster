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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("Keeps a bot's slave miners at MinimumMiners, deployed ones counted, as docs/design/slave-miner.md describes.",
		"The miners seek ore and deploy by themselves.")]
	public class SlaveMinerBotModuleInfo : ConditionalTraitInfo
	{
		[FieldLoader.Require]
		[ActorReference]
		[Desc("The slave miner the bot builds.")]
		public readonly string BuildType = null;

		[FieldLoader.Require]
		[ActorReference]
		[Desc("The actors the bot counts as its slave miners: the miner and its deployed form.")]
		public readonly HashSet<string> CountedTypes = new();

		[Desc("How many slave miners the bot keeps.")]
		public readonly int MinimumMiners = 0;

		[Desc("How often, in ticks, the bot counts its slave miners.")]
		public readonly int ScanInterval = 75;

		public override object Create(ActorInitializer init) { return new SlaveMinerBotModule(init.Self, this); }
	}

	public class SlaveMinerBotModule : ConditionalTrait<SlaveMinerBotModuleInfo>, IBotTick
	{
		public SlaveMinerBotModule(Actor self, SlaveMinerBotModuleInfo info)
			: base(info) { }

		void IBotTick.BotTick(IBot bot)
		{
			throw new NotImplementedException();
		}
	}
}
