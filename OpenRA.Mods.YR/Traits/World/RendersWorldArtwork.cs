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

using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World | SystemActors.EditorWorld)]
	[Desc("Renders the world at the resolution of the artwork that the player chose.")]
	public class RendersWorldArtworkInfo : TraitInfo
	{
		public override object Create(ActorInitializer init) { return new RendersWorldArtwork(); }
	}

	public class RendersWorldArtwork : INotifyCreated, INotifyActorDisposing
	{
		void INotifyCreated.Created(Actor self)
		{
			var artwork = Game.ModData.Manifest.Get<WorldArtwork>().Selected(Game.ModData.ModFiles);
			Game.Renderer?.SetWorldRenderScale(artwork?.Resolution ?? 1);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			Game.Renderer?.SetWorldRenderScale(1);
		}
	}
}
