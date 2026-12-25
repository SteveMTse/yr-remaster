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

using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Widgets.Logic;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MixedSelectionDeployLogicTest
	{
		const DeployToggle None = DeployToggle.None;
		const DeployToggle Deploys = DeployToggle.Deploys;
		const DeployToggle Undeploys = DeployToggle.Undeploys;

		[Test]
		public void AMixedSelectionDeploysOnlyThoseThatHaveNot()
		{
			Assert.That(MixedSelectionDeployLogic.Choose(new[] { Undeploys, Deploys, Undeploys, Deploys }), Is.EqualTo(new[] { 1, 3 }));
		}

		[Test]
		public void WhatIsNoToggleGoesWithAMixedSelectionsDeployers()
		{
			Assert.That(MixedSelectionDeployLogic.Choose(new[] { None, Undeploys, Deploys, None }), Is.EqualTo(new[] { 0, 2, 3 }));
		}

		[TestCase(new[] { Undeploys, Undeploys })]
		[TestCase(new[] { Deploys, Deploys })]
		[TestCase(new[] { Undeploys, None, Undeploys })]
		[TestCase(new[] { None, Deploys })]
		[TestCase(new[] { None, None })]
		[TestCase(new DeployToggle[0])]
		public void ASelectionWhoseTogglesAgreeIsLeftToTheEngine(DeployToggle[] toggles)
		{
			Assert.That(MixedSelectionDeployLogic.Choose(toggles), Is.Null);
		}

		[TestCase(DeployState.Undeployed, ExpectedResult = Deploys)]
		[TestCase(DeployState.Deploying, ExpectedResult = Undeploys)]
		[TestCase(DeployState.Deployed, ExpectedResult = Undeploys)]
		[TestCase(DeployState.Undeploying, ExpectedResult = Deploys)]
		public DeployToggle AnOrderUndeploysAUnitThatHasOrWillHaveDeployed(DeployState state)
		{
			return MixedSelectionDeployLogic.Classify(state);
		}
	}
}
