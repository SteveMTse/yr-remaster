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
using System.IO;
using OpenRA.FileSystem;
using OpenRA.Graphics;
using OpenRA.Mods.Cnc.FileFormats;
using OpenRA.Mods.Cnc.Graphics;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World | SystemActors.EditorWorld)]
	[Desc("Loads voxel models, as VoxelCache does, and evens out what their files may differ in: every voxel is drawn",
		"equally large (D-138), and all voxels of an image have the same kind of normals, Red Alert 2's where they have",
		"both games' (D-137).")]
	public class UniformVoxelCacheInfo : TraitInfo, IModelCacheInfo
	{
		public override object Create(ActorInitializer init) { return new UniformVoxelCache(init.Self.World.Map); }
	}

	public sealed class UniformVoxelCache : IModelCache, INotifyActorDisposing
	{
		readonly IReadOnlyFileSystem fileSystem;
		readonly VoxelLoader loader;
		readonly UniformModels models;
		readonly Dictionary<string, Dictionary<string, IModel>> images = new();

		public UniformVoxelCache(Map map)
		{
			fileSystem = map;
			loader = new VoxelLoader(map);
			models = new UniformModels(ReadVoxel, ReadAnimation,
				(voxel, animation, files) => new Voxel(loader, voxel, animation, files));

			foreach (var (image, sequences) in map.Rules.ModelSequences)
			{
				Game.ModData.LoadScreen.Display();
				try
				{
					images.Add(image, models.OfImage(sequences.Value.ToDictionary(sequence => FilesOf(image, sequence))));
				}
				catch (FileNotFoundException e)
				{
					// As in the engine's cache, a model without a file is missed only by an actor that is drawn with it.
					Console.WriteLine(e);
					Log.Write("debug", e.Message);
				}
			}

			loader.RefreshBuffer();
			loader.Finish();
		}

		/// <summary>
		/// The voxel and the animation, without their extensions, that a sequence of <paramref name="image"/> names as
		/// <c>voxel, animation</c>: the voxel's own if it names none, and the image's if it names neither.
		/// </summary>
		public static (string Vxl, string Hva) FilesOf(string image, MiniYaml sequence)
		{
			var names = sequence.Value?.Split(',', StringSplitOptions.RemoveEmptyEntries) ?? Array.Empty<string>();
			var vxl = names.Length > 0 ? names[0].Trim() : image;
			return (vxl, names.Length > 1 ? names[1].Trim() : vxl);
		}

		VxlReader ReadVoxel(string name)
		{
			using (var stream = fileSystem.Open(name + ".vxl"))
				return new VxlReader(stream);
		}

		HvaReader ReadAnimation(string name)
		{
			using (var stream = fileSystem.Open(name + ".hva"))
				return new HvaReader(stream, name + ".hva");
		}

		Dictionary<string, IModel> SequencesOf(string model)
		{
			if (images.TryGetValue(model, out var sequences))
				return sequences;

			throw new InvalidOperationException($"Model `{model}` does not have any sequences defined.");
		}

		IModel IModelCache.GetModel(string model)
		{
			return models.OfImage(new() { [model] = (model, model) })[model];
		}

		IModel IModelCache.GetModelSequence(string model, string sequence)
		{
			if (SequencesOf(model).TryGetValue(sequence, out var found))
				return found;

			throw new InvalidOperationException($"Model `{model}` does not have a sequence `{sequence}`");
		}

		bool IModelCache.HasModelSequence(string model, string sequence)
		{
			return SequencesOf(model).ContainsKey(sequence);
		}

		IVertexBuffer<ModelVertex> IModelCache.VertexBuffer => loader.VertexBuffer;

		void INotifyActorDisposing.Disposing(Actor self)
		{
			loader.Dispose();
		}
	}
}
