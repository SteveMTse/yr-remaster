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
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionTeamsYamlTest
	{
		const string Teams = @"
StrayDistance: 2c0
Plane: plane
Scripts:
	raid:
		Name: The raid
		Steps:
			0: MoveTo
				Waypoint: 7
			1: RegisterSuccess
Types:
	raiders:
		Name: Raiders
		House: Red
		Members: htnk, htnk, e2
		Script: raid
		Waypoint: 4
		TransportWaypoint: 5
		Tag: bridge
		Max: 2
		Priority: 3
		Group: 6
		TakesAnyGroup: true
		LetsMembersGo: true
		ReplacesLosses: true
		IsAggressive: true
		IgnoresAttacks: true
		ArrivesLoaded: true
		ArrivesByPlane: true
		TransportsReturn: true
		DefendsBase: true
		Level: 1
		MindControlled: BioReactor
	plain:
		House: Blue
		Members: e1
";

		[Test]
		public void EveryFieldOfATeamIsLoaded()
		{
			var info = Load<MissionTeamsInfo>(Teams);
			var script = info.Scripts.Single();
			Assert.That(script.Id, Is.EqualTo("raid"));
			Assert.That(script.Name, Is.EqualTo("The raid"));
			Assert.That(((MoveToStep)script.Steps[0]).Waypoint, Is.EqualTo(7));
			Assert.That(script.Steps[1], Is.TypeOf<RegisterSuccessStep>());

			var raiders = info.Types[0];
			Assert.That(raiders.Id, Is.EqualTo("raiders"));
			Assert.That(raiders.Name, Is.EqualTo("Raiders"));
			Assert.That(raiders.House, Is.EqualTo("Red"));
			Assert.That(raiders.Members, Is.EqualTo(new[] { "htnk", "htnk", "e2" }));
			Assert.That(raiders.Script, Is.EqualTo("raid"));
			Assert.That(raiders.Waypoint, Is.EqualTo(4));
			Assert.That(raiders.TransportWaypoint, Is.EqualTo(5));
			Assert.That(raiders.Tag, Is.EqualTo("bridge"));
			Assert.That(raiders.Max, Is.EqualTo(2));
			Assert.That(raiders.Priority, Is.EqualTo(3));
			Assert.That(raiders.Group, Is.EqualTo(6));
			Assert.That(raiders.TakesAnyGroup, Is.True);
			Assert.That(raiders.LetsMembersGo, Is.True);
			Assert.That(raiders.ReplacesLosses, Is.True);
			Assert.That(raiders.IsAggressive, Is.True);
			Assert.That(raiders.IgnoresAttacks, Is.True);
			Assert.That(raiders.ArrivesLoaded, Is.True);
			Assert.That(raiders.ArrivesByPlane, Is.True);
			Assert.That(raiders.TransportsReturn, Is.True);
			Assert.That(raiders.DefendsBase, Is.True);
			Assert.That(raiders.Level, Is.EqualTo(1));
			Assert.That(raiders.MindControlled, Is.EqualTo(ControlledUnits.BioReactor));
		}

		// The importer leaves out what a team has without the field.
		[Test]
		public void ATeamNeedsOnlyItsHouseAndItsMembers()
		{
			var plain = Load<MissionTeamsInfo>(Teams).Types[1];
			Assert.That(plain.Name, Is.Null);
			Assert.That(plain.Script, Is.Null);
			Assert.That(plain.Waypoint, Is.Null);
			Assert.That(plain.TransportWaypoint, Is.Null);
			Assert.That(plain.Tag, Is.Null);
			Assert.That(plain.Max, Is.EqualTo(-1));
			Assert.That(plain.Priority, Is.Zero);
			Assert.That(plain.Group, Is.EqualTo(-1));
			Assert.That(plain.Level, Is.Zero);
			Assert.That(plain.MindControlled, Is.EqualTo(ControlledUnits.Keep));

			var wishes = new[]
			{
				plain.TakesAnyGroup, plain.LetsMembersGo, plain.ReplacesLosses, plain.IsAggressive, plain.IgnoresAttacks,
				plain.ArrivesLoaded, plain.ArrivesByPlane, plain.TransportsReturn, plain.DefendsBase
			};
			Assert.That(wishes, Is.All.False);
		}

		[Test]
		public void ATeamWithoutMembersIsRefused()
		{
			var refusal = Assert.Throws<YamlException>(() => Load<MissionTeamsInfo>(Teams.Replace("		Members: e1\n", ""))).Message;
			Assert.That(refusal, Does.Contain("triggers.yaml:34").And.Contain("Members"));
		}

		[Test]
		public void ATeamMayComeForWhoeverMakesIt()
		{
			var teams = Load<MissionTeamsInfo>(Teams.Replace("		House: Blue\n", ""));
			Assert.That(teams.Types.Count(t => t.House == null), Is.EqualTo(1));
		}

		[Test]
		public void AWordThatATeamDoesNotKnowIsRefused()
		{
			var text = Teams.Replace("MindControlled: BioReactor", "MindControlled: Release");
			Assert.Throws<YamlException>(() => Load<MissionTeamsInfo>(text));
		}
	}
}
