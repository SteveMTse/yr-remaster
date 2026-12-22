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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// The speeches that wait until the one before them is over. One that waits or is being spoken isn't taken again, as a
	/// trigger that springs over and over would have it spoken long after what it speaks of.
	/// </summary>
	public sealed class SpeechQueue
	{
		readonly Queue<string> waiting = new();
		string spoken;

		public void Add(string speech)
		{
			if (speech != spoken && !waiting.Contains(speech))
				waiting.Enqueue(speech);
		}

		/// <summary>Takes the next speech, as the one before it is over; null if none waits.</summary>
		public string Next()
		{
			spoken = waiting.Count > 0 ? waiting.Dequeue() : null;
			return spoken;
		}
	}
}
