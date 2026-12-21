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
using NUnit.Framework;
using OpenRA.Mods.YR.UtilityCommands;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionMapFieldsTest
	{
		// One line of each section that says nothing but what stands where, and faces the original's north.
		static readonly Dictionary<string, string> Plain = new()
		{
			{ "Structures", "Us,HALL,256,10,20,0,None,1,0,1,0,0,None,None,None,1,0" },
			{ "Units", "Us,CART,256,10,20,0,Odd,None,0,-1,0,-1,1,0" },
			{ "Infantry", "Us,GUARD,256,10,20,0,Odd,0,None,0,-1,0,1,0" },
			{ "Aircraft", "Us,PLANE,256,10,20,0,Odd,None,0,-1,1,0" }
		};

		static string[] LineOf(string section, params (int Field, string Value)[] changes)
		{
			var fields = Plain[section].Split(',');
			foreach (var (field, value) in changes)
				fields[field] = value;

			return fields;
		}

		static string[] PartsOf(string section, params (int Field, string Value)[] changes)
		{
			var fields = LineOf(section, changes);
			var parts = section == "Structures" ? MissionMapFields.PartsOfBuilding(fields) : MissionMapFields.PartsOfUnit(section, fields);
			return parts.Select(part => $"{part.Key}: {part.Value.Value}").ToArray();
		}

		[TestCase("Structures", "Structure")]
		[TestCase("Units", "Unit")]
		[TestCase("Infantry", "Infantry")]
		[TestCase("Aircraft", "Aircraft")]
		public void ALineWithoutAnythingSpecialSaysNothingMore(string section, string name)
		{
			Assert.That(MissionMapFields.NameOf(section), Is.EqualTo(name));
			Assert.That(PartsOf(section), Is.Empty);
			Assert.That(MissionMapFields.Lacking(section, LineOf(section)), Is.Empty);
		}

		[TestCase("Units", 8, 12)]
		[TestCase("Infantry", 9, 12)]
		[TestCase("Aircraft", 8, 10)]
		public void AUnitSaysWhatItDoesItsRankItsGroupAndWhetherItIsRecruited(string section, int veterancy, int recruited)
		{
			Assert.That(PartsOf(section, (6, "area guard")), Is.EqualTo(new[] { "Posture: AreaGuard" }));
			Assert.That(PartsOf(section, (veterancy, "200")), Is.EqualTo(new[] { "Rank: 2" }));
			Assert.That(PartsOf(section, (veterancy, "199")), Is.EqualTo(new[] { "Rank: 1" }));
			Assert.That(PartsOf(section, (veterancy, "99")), Is.Empty);
			Assert.That(PartsOf(section, (veterancy + 1, "7")), Is.EqualTo(new[] { "Group: 7" }));
			Assert.That(PartsOf(section, (recruited, "0")), Is.EqualTo(new[] { "IsRecruited: false" }));
		}

		[Test]
		public void ABuildingSaysWhetherTheComputerSellsOrRepairsIt()
		{
			Assert.That(PartsOf("Structures", (7, "0")), Is.EqualTo(new[] { "IsSold: false" }));
			Assert.That(PartsOf("Structures", (15, "0")), Is.EqualTo(new[] { "IsRepaired: false" }));
		}

		[TestCase("Structures", 9, "0", "power switched off")]
		[TestCase("Structures", 10, "1", "an upgrade")]
		[TestCase("Structures", 11, "1", "a searchlight")]
		[TestCase("Structures", 16, "1", "its name shown")]
		[TestCase("Units", 10, "1", "a place on a bridge")]
		[TestCase("Units", 11, "3", "a unit to follow")]
		[TestCase("Infantry", 11, "1", "a place on a bridge")]
		public void WhatOursDontHaveIsNamed(string section, int field, string value, string lacking)
		{
			Assert.That(MissionMapFields.Lacking(section, LineOf(section, (field, value))), Is.EqualTo(new[] { lacking }));
		}

		[TestCase("Structures", 5)]
		[TestCase("Units", 5)]
		[TestCase("Infantry", 7)]
		[TestCase("Aircraft", 5)]
		public void TheOriginalsNorthIsTheScreensUpperRight(string section, int facing)
		{
			Assert.That(MissionMapFields.FacingOf(section, LineOf(section)), Is.EqualTo(new WAngle(896)));
			Assert.That(MissionMapFields.FacingOf(section, LineOf(section, (facing, "64"))), Is.EqualTo(new WAngle(640)));
		}

		[Test]
		public void ASoldierStandsInAPartOfItsCell()
		{
			var places = new[] { "0", "2", "3", "4" }.Select(place => MissionMapFields.SubCellOf(LineOf("Infantry", (5, place))));
			Assert.That(places, Is.EqualTo(new SubCell?[] { null, (SubCell)3, (SubCell)1, (SubCell)2 }));
		}

		[Test]
		public void TheGroundListsItsCellsAndTheirPiecesButNoClearOnes()
		{
			// The four bytes at the end belong to no cell.
			var ground = new byte[MissionMapFields.GroundSize(2)];
			Assert.That(ground, Has.Length.EqualTo(26));
			new byte[] { 5, 0, 6, 1, 44, 1, 0, 0, 3, 2, 0 }.CopyTo(ground, 0);
			new byte[] { 7, 0, 8, 0, 255, 255, 0, 0, 0, 0, 0 }.CopyTo(ground, 11);

			Assert.That(MissionMapFields.PiecesOf(ground), Is.EqualTo(new[] { (5, 262, (ushort)300) }));
		}
	}
}
