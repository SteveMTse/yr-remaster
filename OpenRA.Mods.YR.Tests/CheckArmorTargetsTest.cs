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
using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckArmorTargetsTest
	{
		static List<string> Check(params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckArmorTargets.Check(errors.Add, actors);
			return errors;
		}

		static ArmorInfo Armor(string type)
		{
			return TraitYaml.Load<ArmorInfo>(("Type", type));
		}

		[Test]
		public void AnActorThatShowsItsArmorIsLeftAlone()
		{
			Assert.That(Check(new ActorInfo("tank", Armor("Steel"), new TargetableByArmorInfo())), Is.Empty);
		}

		[Test]
		public void AnActorWithoutArmorNeedsNothing()
		{
			Assert.That(Check(new ActorInfo("camera"), new ActorInfo("bare", new ArmorInfo())), Is.Empty);
		}

		[Test]
		public void AnActorThatHidesItsArmorIsReported()
		{
			var errors = Check(new ActorInfo("bridge", Armor("Concrete")));
			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.StartWith("bridge").And.Contain("Concrete"));
		}
	}
}
