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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class WaypointPathTest
	{
		static readonly CPos A = new(10, 10);
		static readonly CPos B = new(20, 10);
		static readonly CPos C = new(20, 20);

		static WaypointPath PathThrough(params CPos[] cells)
		{
			var path = new WaypointPath();
			for (var i = 0; i < cells.Length; i++)
				path.Moved(cells[i], i == 0);

			return path;
		}

		[Test]
		public void AQueuedClickOnTheFirstCellClosesThePath()
		{
			var path = PathThrough(A, B, C);
			Assert.That(path.Closes(A, true), Is.True);
			path.Close();
			Assert.That(path.IsLoop, Is.True);
			Assert.That(path.Cells, Is.EqualTo(new[] { A, B, C }));
		}

		[Test]
		public void AClickThatIsNotQueuedNeverCloses()
		{
			Assert.That(PathThrough(A, B, C).Closes(A, false), Is.False);
		}

		[Test]
		public void AClickOnAnotherCellIsAMove()
		{
			Assert.That(PathThrough(A, B, C).Closes(B, true), Is.False);
		}

		[Test]
		public void AOneCellPathDoesNotClose()
		{
			var path = PathThrough(A);
			Assert.That(path.Closes(A, true), Is.False);
			path.Close();
			Assert.That(path.IsLoop, Is.False);
		}

		[Test]
		public void AMoveThatBeginsAPathEndsALoop()
		{
			var path = PathThrough(A, B);
			path.Close();
			path.Moved(C, true);
			Assert.That(path.IsLoop, Is.False);
			Assert.That(path.Cells, Is.EqualTo(new[] { C }));
		}

		[Test]
		public void AQueuedMoveDoesNotChangeALoop()
		{
			var path = PathThrough(A, B);
			path.Close();
			path.Moved(C, false);
			Assert.That(path.IsLoop, Is.True);
			Assert.That(path.Cells, Is.EqualTo(new[] { A, B }));
			Assert.That(path.Closes(A, true), Is.False);
		}

		[Test]
		public void AQueuedMoveAfterTheLastPathRanOutClosesOnItsOwnFirstCell()
		{
			// A unit moved once to C, then given waypoints A and B once it had arrived.
			var path = PathThrough(C);
			path.Moved(A, true);
			path.Moved(B, false);
			Assert.That(path.Closes(A, true), Is.True);
			Assert.That(path.Closes(C, true), Is.False);
		}

		[Test]
		public void ForgettingEndsTheLoop()
		{
			var path = PathThrough(A, B);
			path.Close();
			path.Forget();
			Assert.That(path.IsLoop, Is.False);
			Assert.That(path.Cells, Is.Empty);
		}
	}
}
