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
using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.UtilityCommands;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ImportMissionCommandTest
	{
		sealed class FootingInfo : TraitInfo, IOccupySpaceInfo
		{
			readonly bool sharesCell;

			public FootingInfo(bool sharesCell) { this.sharesCell = sharesCell; }

			bool IOccupySpaceInfo.SharesCell => sharesCell;

			IReadOnlyDictionary<CPos, SubCell> IOccupySpaceInfo.OccupiedCells(ActorInfo info, CPos location, SubCell subCell) => null;

			public override object Create(ActorInitializer init) { return null; }
		}

		// Columns 3 to 6, rows 5 to 9.
		static readonly Rectangle Bounds = Rectangle.FromLTRB(3, 5, 7, 10);

		static int LastRowIf(Func<int, int, bool> isGround)
		{
			return ImportMissionCommand.LastRow(Bounds, position => isGround(position.U, position.V));
		}

		[Test]
		public void AMapThatGoesOnBelowItsBoundsKeepsThem()
		{
			Assert.That(LastRowIf((_, _) => true), Is.EqualTo(9));
		}

		[TestCase(3)]
		[TestCase(6)]
		public void GroundAtOneEdgeOfTheRowBelowIsEnough(int column)
		{
			Assert.That(LastRowIf((x, row) => row < 10 || (x == column && row == 10)), Is.EqualTo(9));
		}

		[TestCase(2)]
		[TestCase(7)]
		public void GroundBesideTheBoundsCountsForNothing(int column)
		{
			Assert.That(LastRowIf((x, row) => row < 10 || x == column), Is.EqualTo(8));
		}

		[Test]
		public void RowsWithoutGroundAreLeftOut()
		{
			Assert.That(LastRowIf((_, row) => row < 8), Is.EqualTo(6), "the last row with ground, 7, is the one below the bounds");
		}

		[Test]
		public void ARowIsLeftOfAMapWithoutGround()
		{
			Assert.That(LastRowIf((_, _) => false), Is.EqualTo(5));
		}

		[TestCase(true)]
		[TestCase(false)]
		public void ATypeSharesItsCellAsItSays(bool sharesCell)
		{
			var info = new ActorInfo("one", new FootingInfo(sharesCell));
			Assert.That(ImportMissionCommand.SharesCell(info), Is.EqualTo(sharesCell));
		}

		[Test]
		public void ATypeThatTakesUpNoGroundSharesNoCell()
		{
			Assert.That(ImportMissionCommand.SharesCell(new ActorInfo("sign")), Is.False);
		}

		[Test]
		public void ATypeOfTheMissionsOwnIsASoldier()
		{
			Assert.That(ImportMissionCommand.SharesCell(null), Is.True);
		}

		[TestCase(0, DamageState.Undamaged)]
		[TestCase(15, DamageState.Undamaged)]
		[TestCase(16, DamageState.Heavy)]
		[TestCase(31, DamageState.Heavy)]
		[TestCase(32, DamageState.Critical)]
		[TestCase(47, DamageState.Critical)]
		[TestCase(255, DamageState.Critical)]
		public void AWallIsAsDamagedAsItsPicture(byte picture, DamageState state)
		{
			var info = new HealthInfo();
			FieldLoader.LoadField(info, nameof(HealthInfo.HP), "150");
			var inits = new TypeDictionary { new HealthInit(ImportMissionCommand.HealthOfWall(picture)) };
			Assert.That(new Health(new ActorInitializer(null, inits), info).DamageState, Is.EqualTo(state));
		}
	}
}
