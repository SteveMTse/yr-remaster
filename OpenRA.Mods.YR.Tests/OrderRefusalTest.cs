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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// OrderRefusal stands in for the engine's AcceptsOrder in traits that ask each tick, so it must decide as that does.
	[TestFixture]
	public class OrderRefusalTest
	{
		static RejectsOrders Rejecting(string[] reject, string[] except)
		{
			var info = new RejectsOrdersInfo();
			info.Reject.UnionWith(reject);
			info.Except.UnionWith(except);
			return new RejectsOrders(info);
		}

		[Test]
		public void AnActorWithoutTheTraitTakesEveryOrder()
		{
			Assert.That(OrderRefusal.Accepts(System.Array.Empty<RejectsOrders>(), "Move"), Is.True);
		}

		[TestCase("Move", false)]
		[TestCase("AreaGuard", false)]
		[TestCase("Stop", true)]
		public void ATraitWithNoListRejectsAllButItsExceptions(string order, bool accepted)
		{
			var rejects = new[] { Rejecting(System.Array.Empty<string>(), new[] { "Stop" }) };
			Assert.That(OrderRefusal.Accepts(rejects, order), Is.EqualTo(accepted));
		}

		[TestCase("Move", false)]
		[TestCase("AreaGuard", true)]
		public void ATraitWithAListRejectsOnlyThose(string order, bool accepted)
		{
			var rejects = new[] { Rejecting(new[] { "Move" }, System.Array.Empty<string>()) };
			Assert.That(OrderRefusal.Accepts(rejects, order), Is.EqualTo(accepted));
		}

		[Test]
		public void AnExceptionOfOneTraitOverridesAnothersList()
		{
			var rejects = new[]
			{
				Rejecting(new[] { "Move" }, System.Array.Empty<string>()),
				Rejecting(System.Array.Empty<string>(), new[] { "Move" }),
			};

			Assert.That(OrderRefusal.Accepts(rejects, "Move"), Is.True);
		}
	}
}
