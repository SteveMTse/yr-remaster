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
using NUnit.Framework;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.YR.Lint;

namespace OpenRA.Mods.YR.Tests
{
	// A death animation is the trait's DeathSequence with a number its death types append, which the engine's own
	// sequence check reads only as a prefix: an image that lacks one of the numbers passes it, and the game throws.
	[TestFixture]
	public class CheckDeathAnimationsTest
	{
		static readonly string[] NoFactions = Array.Empty<string>();
		static readonly string[] NothingKnown = Array.Empty<string>();

		static List<string> Check(string[] known, string[] factions, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckDeathAnimations.Check(errors.Add, actors, factions, _ => true, (image, animation) => known.Contains($"{image}/{animation}"));
			return errors;
		}

		static WithDeathAnimationInfo Death(string yaml)
		{
			var info = new WithDeathAnimationInfo();
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
			return info;
		}

		static RenderSpritesInfo Sprites(string yaml)
		{
			var info = new RenderSpritesInfo();
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
			return info;
		}

		static string Lacks(string actor, string animation, string image)
		{
			return $"Actor type `{actor}` may play the death animation `{animation}`, which its image `{image}` lacks.";
		}

		// An actor whose own image is `unit` and whose Soviet one is `e2s`, the image the tests of undefined images leave undefined.
		static ActorInfo UnitWithSovietImage()
		{
			return new ActorInfo("unit", Sprites("FactionImages:\n\tsoviet: e2s"), Death("DeathTypes:\n\tBulletDeath: 10"));
		}

		// What the engine's sequences throw when asked about an image they don't define.
		static InvalidOperationException Undefined(string image)
		{
			return new InvalidOperationException($"Image `{image}` does not have any sequences defined.");
		}

		[Test]
		public void AnActorWithoutSpritesIsPassedOver()
		{
			var errors = Check(NothingKnown, NoFactions, new ActorInfo("unit", Death("DeathTypes:\n\tBulletDeath: 1")));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AnImageWithEveryAnimationPasses()
		{
			var known = new[] { "unit/die1", "unit/die10" };
			var errors = Check(known, NoFactions, new ActorInfo("unit", Sprites(""), Death("DeathTypes:\n\tBulletDeath: 1\n\tBruteDeath: 10")));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AnAnimationTheImageLacksIsReported()
		{
			var known = new[] { "unit/die1" };
			var errors = Check(known, NoFactions, new ActorInfo("unit", Sprites(""), Death("DeathTypes:\n\tBulletDeath: 1\n\tBruteDeath: 10")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "die10", "unit") }));
		}

		[Test]
		public void EachNumberOfADeathTypeIsChecked()
		{
			var known = new[] { "unit/die1" };
			var errors = Check(known, NoFactions, new ActorInfo("unit", Sprites(""), Death("DeathTypes:\n\tFireDeath: 1, 2")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "die2", "unit") }));
		}

		[Test]
		public void TheNumberIsAppendedToTheDeathSequence()
		{
			var errors = Check(NothingKnown, NoFactions, new ActorInfo("unit", Sprites(""), Death("DeathSequence: dead\nDeathTypes:\n\tBulletDeath: 5")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "dead5", "unit") }));
		}

		[Test]
		public void WithoutTheSuffixTheDeathSequenceItselfIsChecked()
		{
			const string Yaml = "DeathSequence: dead\nUseDeathTypeSuffix: false\nDeathTypes:\n\tBulletDeath: 5";
			Assert.That(Check(new[] { "unit/dead" }, NoFactions, new ActorInfo("unit", Sprites(""), Death(Yaml))), Is.Empty);
			Assert.That(Check(NothingKnown, NoFactions, new ActorInfo("unit", Sprites(""), Death(Yaml))),
				Is.EqualTo(new[] { Lacks("unit", "dead", "unit") }));
		}

		[Test]
		public void TheImageTheSpritesNameIsChecked()
		{
			var known = new[] { "unit/die1" };
			var errors = Check(known, NoFactions, new ActorInfo("unit", Sprites("Image: e2"), Death("DeathTypes:\n\tBulletDeath: 1")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "die1", "e2") }));
		}

		[Test]
		public void EachFactionsImageIsChecked()
		{
			var known = new[] { "unit/die10" };
			var factions = new[] { "allies", "soviet" };
			var errors = Check(known, factions, new ActorInfo("unit", Sprites("FactionImages:\n\tsoviet: e2s"), Death("DeathTypes:\n\tBruteDeath: 10")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "die10", "e2s") }));
		}

		[Test]
		public void AnAnimationTwoTraitsPlayIsReportedOnce()
		{
			var actor = new ActorInfo("unit", Sprites(""), Death("DeathTypes:\n\tBulletDeath: 10"), Death("DeathTypes:\n\tBruteDeath: 10"));
			Assert.That(Check(NothingKnown, NoFactions, actor), Is.EqualTo(new[] { Lacks("unit", "die10", "unit") }));
		}

		[Test]
		public void EachImageAndAnimationIsAskedAboutOnce()
		{
			var asked = new List<string>();
			var actor = new ActorInfo("unit", Sprites("FactionImages:\n\tallies: e1\n\tsoviet: e1"),
				Death("DeathTypes:\n\tBulletDeath: 1, 1"), Death("DeathTypes:\n\tFireDeath: 1"));
			CheckDeathAnimations.Check(_ => { }, new[] { actor }, new[] { "allies", "soviet" }, _ => true, (image, animation) =>
			{
				asked.Add($"{image}/{animation}");
				return true;
			});

			Assert.That(asked, Is.EquivalentTo(new[] { "e1/die1", "unit/die1" }));
		}

		[Test]
		public void ErrorsAreOrderedByAnimationThenImage()
		{
			var actor = new ActorInfo("unit", Sprites("FactionImages:\n\tsoviet: e2s"), Death("DeathTypes:\n\tBulletDeath: 2, 10"));
			Assert.That(Check(NothingKnown, new[] { "soviet" }, actor), Is.EqualTo(new[]
			{
				Lacks("unit", "die10", "e2s"),
				Lacks("unit", "die10", "unit"),
				Lacks("unit", "die2", "e2s"),
				Lacks("unit", "die2", "unit")
			}));
		}

		[Test]
		public void EachActorIsReportedInTurn()
		{
			var errors = Check(NothingKnown, NoFactions,
				new ActorInfo("first", Sprites(""), Death("DeathTypes:\n\tBulletDeath: 10")),
				new ActorInfo("second", Sprites(""), Death("DeathTypes:\n\tBulletDeath: 10")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("first", "die10", "first"), Lacks("second", "die10", "second") }));
		}

		[Test]
		public void AConditionalTraitIsStillChecked()
		{
			var errors = Check(NothingKnown, NoFactions,
				new ActorInfo("unit", Sprites(""), Death("RequiresCondition: human\nDeathTypes:\n\tBruteDeath: 10")));
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "die10", "unit") }));
		}

		[Test]
		public void AnImageTheSequencesDoNotDefineIsPassedOver()
		{
			var errors = new List<string>();
			CheckDeathAnimations.Check(errors.Add, new[] { UnitWithSovietImage() }, new[] { "soviet" }, image => image == "unit",
				(image, _) => image == "e2s" ? throw Undefined(image) : false);
			Assert.That(errors, Is.EqualTo(new[] { Lacks("unit", "die10", "unit") }));
		}

		[Test]
		public void HasSequenceIsNeverAskedAboutAnImageTheSequencesDoNotDefine()
		{
			var asked = new List<string>();
			CheckDeathAnimations.Check(_ => { }, new[] { UnitWithSovietImage() }, new[] { "soviet" }, image => image == "unit",
				(image, _) =>
				{
					asked.Add(image);
					return true;
				});

			Assert.That(asked, Is.EqualTo(new[] { "unit" }));
		}

		[Test]
		public void AnActorNoneOfWhoseImagesIsDefinedIsPassedOver()
		{
			var errors = new List<string>();
			CheckDeathAnimations.Check(errors.Add, new[] { UnitWithSovietImage() }, new[] { "soviet" }, _ => false,
				(image, _) => throw Undefined(image));
			Assert.That(errors, Is.Empty);
		}
	}
}
