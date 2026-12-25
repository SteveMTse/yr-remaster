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

using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// Text input as SDL takes it, for one field at a time: iOS shows its keyboard while it runs, and macOS may show its
	/// input method's UI.
	/// </summary>
	interface ITextInput
	{
		/// <summary>
		/// Takes text for a field with these bounds, in the UI's units, where SDL places its caret: iOS's keyboard keeps
		/// clear of it.
		/// </summary>
		void Start(Rectangle field);

		/// <summary>Takes no more text.</summary>
		void Stop();
	}
}
