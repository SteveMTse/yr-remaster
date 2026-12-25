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
		[Test]
		public void AMixedSelectionDeploysOnlyThoseThatHaveNot()
		{
			Assert.That(MixedSelectionDeployLogic.Choose(new[] { true, false, true, false }), Is.EqualTo(new[] { 1, 3 }));
		}

		[Test]
		public void ASelectionThatAllHaveDeployedIsLeftToTheEngine()
		{
			Assert.That(MixedSelectionDeployLogic.Choose(new[] { true, true }), Is.Null);
		}

		[Test]
		public void ASelectionThatNoneHaveDeployedIsLeftToTheEngine()
		{
			Assert.That(MixedSelectionDeployLogic.Choose(new[] { false, false }), Is.Null);
		}

		[Test]
		public void AnEmptySelectionIsLeftToTheEngine()
		{
			Assert.That(MixedSelectionDeployLogic.Choose(System.Array.Empty<bool>()), Is.Null);
		}

		[TestCase(DeployState.Undeployed, ExpectedResult = false)]
		[TestCase(DeployState.Deploying, ExpectedResult = true)]
		[TestCase(DeployState.Deployed, ExpectedResult = true)]
		[TestCase(DeployState.Undeploying, ExpectedResult = false)]
		public bool AnOrderUndeploysAUnitThatHasOrWillHaveDeployed(DeployState state)
		{
			return MixedSelectionDeployLogic.WouldUndeploy(state);
		}
	}
}
