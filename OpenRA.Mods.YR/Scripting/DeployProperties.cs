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

using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("General")]
	public class DeployProperties : ScriptActorProperties, Requires<GrantConditionOnDeployInfo>
	{
		readonly GrantConditionOnDeploy deploy;

		public DeployProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			deploy = self.Trait<GrantConditionOnDeploy>();
		}

		[Desc("Where the actor's deploy toggle stands: Undeployed, Deploying, Deployed or Undeploying.")]
		public string DeployState => deploy.DeployState.ToString();

		// The engine's scripting can deploy only an actor that transforms, and a test should deploy as a player does.
		[ScriptActorPropertyActivity]
		[Desc("Order the actor to deploy, or to undeploy if it is deployed, as a player's queued order does: after the",
			"actor's current activities. Nothing happens if the ground under the actor doesn't allow it to deploy.")]
		public void OrderDeploy()
		{
			deploy.ResolveOrder(Self, new Order("GrantConditionOnDeploy", Self, true));
		}
	}
}
