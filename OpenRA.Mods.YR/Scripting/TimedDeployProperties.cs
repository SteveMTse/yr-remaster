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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("General")]
	public class TimedDeployProperties : ScriptActorProperties, Requires<GrantTimedConditionOnDeployInfo>
	{
		readonly GrantTimedConditionOnDeploy[] deploys;

		public TimedDeployProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			deploys = self.TraitsImplementing<GrantTimedConditionOnDeploy>().ToArray();
		}

		// The engine's scripting can't deploy an actor for a time, and a test should deploy as a player does: the order
		// reaches each such deploy the player could order.
		[ScriptActorPropertyActivity]
		[Desc("Order the actor to deploy for a time, as a player's queued order does: after the actor's current",
			"activities. Nothing happens while the deploy charges, or while it is paused or disabled.")]
		public void OrderTimedDeploy()
		{
			foreach (var deploy in deploys)
			{
				var issuer = (IIssueDeployOrder)deploy;
				if (issuer.CanIssueDeployOrder(Self, true))
					((IResolveOrder)deploy).ResolveOrder(Self, issuer.IssueDeployOrder(Self, true));
			}
		}
	}
}
