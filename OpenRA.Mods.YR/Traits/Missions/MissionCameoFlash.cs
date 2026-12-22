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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("Has the picture of a type flash in the sidebar when a mission points it out.")]
	public class MissionCameoFlashInfo : TraitInfo
	{
		[Desc("How much of the picture a flash covers, in its pixels.")]
		public readonly Size Size = new(60, 48);

		[Desc("How white a flash is, from 0 for not at all to 255.")]
		public readonly byte Strength = 128;

		[Desc("The ticks that a flash lasts, and those until the next.")]
		public readonly int Interval = 5;

		[PaletteReference]
		[Desc("Any palette: the flash has its own colours, but the sidebar asks for one.")]
		public readonly string Palette = "chrome";

		public override object Create(ActorInitializer init) { return new MissionCameoFlash(this); }
	}

	/// <summary>Only the sidebar looks at it, so nothing here reaches the simulation.</summary>
	public class MissionCameoFlash : IProductionIconOverlay, ITick, INotifyActorDisposing
	{
		readonly MissionCameoFlashInfo info;
		readonly Lazy<Sprite> sprite;
		int ticksLeft;

		public MissionCameoFlash(MissionCameoFlashInfo info)
		{
			this.info = info;
			sprite = new Lazy<Sprite>(MakeSprite);
		}

		/// <summary>The type whose picture flashes, or null.</summary>
		public string Type { get; private set; }

		Sprite IProductionIconOverlay.Sprite => sprite.Value;
		string IProductionIconOverlay.Palette => info.Palette;

		public void Flash(string type, int ticks)
		{
			Type = type;
			ticksLeft = ticks;
		}

		float2 IProductionIconOverlay.Offset(float2 iconSize)
		{
			return float2.Zero;
		}

		bool IProductionIconOverlay.IsOverlayActive(ActorInfo ai)
		{
			return ai.Name == Type && ticksLeft / info.Interval % 2 == 0;
		}

		void ITick.Tick(Actor self)
		{
			if (Type != null && --ticksLeft < 0)
				Type = null;
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			if (sprite.IsValueCreated)
				sprite.Value.Sheet.Dispose();
		}

		Sprite MakeSprite()
		{
			var sheet = new Sheet(SheetType.BGRA, info.Size.NextPowerOf2());

			// White whose colour is multiplied by its alpha already, as the renderer has it: the same in every channel.
			Array.Fill(sheet.GetData(), info.Strength);
			sheet.CommitBufferedData();
			return new Sprite(sheet, new Rectangle(int2.Zero, info.Size), TextureChannel.RGBA);
		}
	}
}
