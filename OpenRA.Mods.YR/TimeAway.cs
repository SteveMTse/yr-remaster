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

namespace OpenRA.Mods.YR
{
	/// <summary>The steps that a game takes in the app's time away, on its world and its files.</summary>
	public interface ITimeAwaySteps
	{
		/// <summary>Asks the server to write the save that the app leaves with.</summary>
		void RequestSave();

		void Pause();

		void Unpause();

		/// <summary>Marks the written save, which the main menu offers to continue at the next start (D-294).</summary>
		void MarkTheSave();

		void ClearTheMark();
	}

	/// <summary>
	/// A single-player game's side of the iOS app's time away from the screen (docs/design/ios-port.md), apart from the world
	/// and the files that its steps act on. As the app leaves, a game that can be saved is saved and, unless the player
	/// paused it, paused; once the save is written, it is marked for the next start, in case iOS ends the app meanwhile. As
	/// the app returns, the mark goes and the game goes on.
	/// </summary>
	public sealed class TimeAway
	{
		readonly ITimeAwaySteps steps;

		// Whether the app left with the game saved, which its return then takes back.
		bool left;

		// What to do once the save that the app left with is written; null while none is awaited.
		Action whenSaved;

		bool pausedForTheApp;

		public TimeAway(ITimeAwaySteps steps)
		{
			this.steps = steps;
		}

		/// <summary>
		/// The app leaves the screen. Returns false, having done nothing, if the game can't be saved. Otherwise
		/// <paramref name="whenSaved"/> runs once the save is written and marked, unless the app returns first.
		/// </summary>
		public bool Leave(bool canSave, bool playerPaused, Action whenSaved)
		{
			if (!canSave)
				return false;

			// The engine sends a save request at once and a pause with a frame's orders still to come, so the save is of the
			// game as it was playing, and the game that it resumes doesn't start paused.
			left = true;
			this.whenSaved = whenSaved;
			steps.RequestSave();

			// A game the player paused stays theirs to go on with.
			if (!playerPaused)
			{
				steps.Pause();
				pausedForTheApp = true;
			}

			return true;
		}

		/// <summary>The server wrote a save: the one that the app left with, or one of the player's own.</summary>
		public void Saved()
		{
			if (whenSaved == null)
				return;

			steps.MarkTheSave();
			var saved = whenSaved;
			whenSaved = null;
			saved();
		}

		/// <summary>
		/// The app is back on the screen. iOS also reports this as the app starts, when there is nothing to take back, and
		/// the mark that may be there then is the main menu's to offer (D-294).
		/// </summary>
		public void Return()
		{
			if (!left)
				return;

			// A save still on its way must not mark the game as left.
			left = false;
			whenSaved = null;
			steps.ClearTheMark();
			if (pausedForTheApp)
			{
				steps.Unpause();
				pausedForTheApp = false;
			}
		}
	}
}
