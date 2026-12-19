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
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each death animation an actor may play is in its image. <c>WithDeathAnimation</c> plays its
	/// <c>DeathSequence</c> with a number its death types give appended, and the engine's sequence check reads that field
	/// only as a prefix, so an image that lacks one of the numbered animations passes it, and the game throws when the
	/// actor dies that way: as the rocketeer would by the brute's blow, its image inheriting no soldier's animations.
	/// The mod's rules are checked against each tileset's sequences, and a map's own rules against the map's.
	/// </summary>
	public class CheckDeathAnimations : ILintSequencesPass, ILintMapPass
	{
		void ILintSequencesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules, SequenceSet sequences)
		{
			Run(emitError, rules, sequences);
		}

		// The engine checks a map's own rules only with the rules passes, which can't see the sequences, and a map's own
		// sequences only against the mod's rules: this pass checks what the map plays with, its rules and its sequences.
		void ILintMapPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Map map)
		{
			if (map.RuleDefinitions != null || map.SequenceDefinitions != null)
				Run(emitError, map.Rules, map.Sequences);
		}

		static void Run(Action<string> emitError, Ruleset rules, SequenceSet sequences)
		{
			var factions = rules.Actors[SystemActors.World].TraitInfos<FactionInfo>().Select(f => f.InternalName).ToArray();
			var images = sequences.Images.ToHashSet();
			Check(emitError, rules.Actors.Values, factions, images.Contains, sequences.HasSequence);
		}

		/// <summary>
		/// Reports each death animation that an actor among <paramref name="actors"/> may play and that one of its images
		/// lacks, once for each actor, image and animation, naming all three.
		/// <list type="bullet">
		/// <item>An actor's images are the ones its <c>RenderSprites</c> gives with no faction and with each of
		/// <paramref name="factions"/>; an actor without <c>RenderSprites</c> is passed over.</item>
		/// <item>The animations are those of each of its <c>WithDeathAnimation</c> traits, whatever their conditions: the
		/// trait's <c>DeathSequence</c> with each number its <c>DeathTypes</c> give appended or, where
		/// <c>UseDeathTypeSuffix</c> is off, the <c>DeathSequence</c> itself.</item>
		/// <item><paramref name="hasImage"/> tells whether the sequences define an image at all. One they don't is passed
		/// over: the engine's sequence check reports it, and asking the sequences about its animations throws.</item>
		/// <item><paramref name="hasSequence"/> tells whether an image, as the first argument, has an animation, as the
		/// second.</item>
		/// </list>
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors, IEnumerable<string> factions,
			Func<string, bool> hasImage, Func<string, string, bool> hasSequence)
		{
			var factionNames = factions.ToArray();

			foreach (var actor in actors)
			{
				var renderSprites = actor.TraitInfoOrDefault<RenderSpritesInfo>();
				if (renderSprites == null)
					continue;

				// Two factions may name the same image and two death traits the same animation, so each pair is asked about once.
				var images = new List<string> { renderSprites.GetImage(actor, null) };
				images.AddRange(factionNames.Select(f => renderSprites.GetImage(actor, f)));

				var animations = new HashSet<string>();
				foreach (var death in actor.TraitInfos<WithDeathAnimationInfo>())
				{
					if (!death.UseDeathTypeSuffix)
					{
						animations.Add(death.DeathSequence);
						continue;
					}

					foreach (var numbers in death.DeathTypes.Values)
						foreach (var number in numbers)
							animations.Add(death.DeathSequence + number);
				}

				var orderedImages = images.Distinct().Where(hasImage).OrderBy(i => i, StringComparer.Ordinal).ToArray();
				foreach (var animation in animations.OrderBy(a => a, StringComparer.Ordinal))
					foreach (var image in orderedImages)
						if (!hasSequence(image, animation))
							emitError($"Actor type `{actor.Name}` may play the death animation `{animation}`, which its image `{image}` lacks.");
			}
		}
	}
}
