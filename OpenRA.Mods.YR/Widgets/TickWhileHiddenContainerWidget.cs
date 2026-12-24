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

using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A container whose widgets and logic go on ticking while it is hidden, where the engine stops a hidden widget's
	/// whole subtree. The iPhone's drawer hides the sidebar most of the time, and the sidebar's ticks play the radar's
	/// and the cash counter's sounds (docs/design/adaptive-ui.md). Hidden, it draws nothing and takes no input, as any
	/// widget; a widget inside it that is hidden itself still stops.
	/// </summary>
	public class TickWhileHiddenContainerWidget : ContainerWidget
	{
		public TickWhileHiddenContainerWidget() { }

		protected TickWhileHiddenContainerWidget(TickWhileHiddenContainerWidget other)
			: base(other) { }

		public override void TickOuter()
		{
			Tick();
			foreach (var child in Children)
				child.TickOuter();

			if (LogicObjects != null)
				foreach (var logic in LogicObjects)
					logic.Tick();
		}

		public override Widget Clone() { return new TickWhileHiddenContainerWidget(this); }
	}
}
