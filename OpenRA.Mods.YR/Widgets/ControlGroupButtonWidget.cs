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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A button that also takes the right button, which a touch screen's hold gives off the map
	/// (docs/design/touch-input.md): the control-group strip makes the selection a group with it.
	/// </summary>
	public class ControlGroupButtonWidget : ButtonWidget
	{
		public Action OnRightClick = () => { };

		[ObjectCreator.UseCtor]
		public ControlGroupButtonWidget(ModData modData)
			: base(modData) { }

		protected ControlGroupButtonWidget(ControlGroupButtonWidget other)
			: base(other)
		{
			OnRightClick = other.OnRightClick;
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			if (mi.Button != MouseButton.Right)
				return base.HandleMouseInput(mi);

			if (mi.Event == MouseInputEvent.Down)
				return TakeMouseFocus(mi);

			if (mi.Event != MouseInputEvent.Up || !HasMouseFocus)
				return false;

			// Like a left click, it counts only where it was pressed.
			if (RenderBounds.Contains(mi.Location) && !IsDisabled())
				OnRightClick();

			return YieldMouseFocus(mi);
		}

		public override Widget Clone() { return new ControlGroupButtonWidget(this); }
	}
}
