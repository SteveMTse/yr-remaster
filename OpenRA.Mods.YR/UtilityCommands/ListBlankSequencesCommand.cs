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
using System.Linq;
using OpenRA.Graphics;

namespace OpenRA.Mods.YR.UtilityCommands
{
	public sealed class ListBlankSequencesCommand : IUtilityCommand
	{
		// Which of a pixel's four bytes holds the sprite in each channel of a sheet, as the engine lays them out.
		static readonly int[] ChannelBytes = { 2, 1, 0, 3 };

		string IUtilityCommand.Name => "--list-blank-sequences";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length == 1;
		}

		[Desc("List the sequences of the images in the mod's own files in which no frame shows anything, for tools/import.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			// The engine's code assumes that Game.ModData is set.
			var modData = Game.ModData = utility.ModData;
			var own = OwnImages(modData);

			foreach (var tileset in modData.DefaultTerrainInfo.Keys.OrderBy(t => t, StringComparer.Ordinal))
			{
				using (var sequences = new SequenceSet(modData.DefaultFileSystem, modData, tileset, null))
				{
					sequences.LoadSprites();
					foreach (var image in sequences.Images.Where(own.Contains))
						foreach (var name in sequences.Sequences(image))
							if (IsBlank(sequences.GetSequence(image, name)))
								Console.WriteLine($"{tileset}: {image}.{name}");
				}
			}
		}

		/// <summary>The images that the mod's own files name. What another mod's art leaves blank is its own business.</summary>
		static HashSet<string> OwnImages(ModData modData)
		{
			return modData.Manifest.Sequences
				.Where(file => file.StartsWith(modData.Manifest.Id + "|", StringComparison.Ordinal))
				.SelectMany(file => MiniYaml.FromStream(modData.DefaultFileSystem.Open(file), file))
				.Select(image => image.Key)
				.ToHashSet();
		}

		/// <summary>Whether no frame of the sequence shows anything, whichever way it faces. Shadows don't count.</summary>
		public static bool IsBlank(ISpriteSequence sequence)
		{
			for (var facing = 0; facing < sequence.Facings; facing++)
				for (var frame = 0; frame < sequence.Length; frame++)
					if (!IsBlank(sequence.GetSprite(frame, new WAngle(1024 * facing / sequence.Facings))))
						return false;

			return true;
		}

		/// <summary>Whether no pixel of the sprite shows anything. One without any pixels is blank.</summary>
		public static bool IsBlank(Sprite sprite)
		{
			var data = sprite.Sheet.GetData();
			var stride = sprite.Sheet.Size.Width;
			var channel = sprite.Channel == TextureChannel.RGBA ? TextureChannel.Alpha : sprite.Channel;

			// A sprite that is drawn mirrored runs from right to left, or from the bottom up.
			var bounds = sprite.Bounds;
			for (var y = Math.Min(bounds.Top, bounds.Bottom); y < Math.Max(bounds.Top, bounds.Bottom); y++)
				for (var x = Math.Min(bounds.Left, bounds.Right); x < Math.Max(bounds.Left, bounds.Right); x++)
					if (data[4 * (y * stride + x) + ChannelBytes[(int)channel]] != 0)
						return false;

			return true;
		}
	}
}
