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
using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Primitives;
using OpenRA.Support;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// A widget of a chrome layout file among the tests' fixtures, laid out for a window as Widget.Initialize lays it
	/// out: from the expressions of its X, Y, Width and Height, with the window's variables and its parent's size, and
	/// for X and Y its own size too, and with the variables that the logic that loads it gives, as a dropdown's width. An
	/// expression that names a variable the layout doesn't have fails the test, where the engine would count the variable
	/// as nothing.
	/// </summary>
	public sealed class LaidOutWidget
	{
		static readonly IReadOnlyDictionary<string, int> NoSubstitutions = new Dictionary<string, int>();

		readonly MiniYaml yaml;
		readonly List<LaidOutWidget> children = new();

		/// <summary>The widget's key in its file: its type and its id, as <c>Button@JOIN_BUTTON</c>.</summary>
		public readonly string Key;

		public readonly LaidOutWidget Parent;

		/// <summary>Its bounds in its parent, as Widget.Bounds has them.</summary>
		public readonly Rectangle Bounds;

		/// <summary>Its bounds on the screen, counted from the safe area's top left corner, as Widget.RenderBounds has them.</summary>
		public readonly Rectangle ScreenBounds;

		LaidOutWidget(MiniYamlNode node, LaidOutWidget parent, WindowLayout window, IReadOnlyDictionary<string, int> substitutions)
		{
			Key = node.Key;
			Parent = parent;
			yaml = node.Value;

			var variables = new Dictionary<string, int>(substitutions);
			Widget.AddWindowSubstitutions(variables, window.SafeArea, window.Window, window.TouchLayout);
			var parentSize = parent?.Bounds.Size ?? window.SafeArea.Size;
			variables.Add("PARENT_WIDTH", parentSize.Width);
			variables.Add("PARENT_HEIGHT", parentSize.Height);

			var width = Evaluate("Width", variables);
			var height = Evaluate("Height", variables);
			variables.Add("WIDTH", width);
			variables.Add("HEIGHT", height);
			Bounds = new Rectangle(Evaluate("X", variables), Evaluate("Y", variables), width, height);
			ScreenBounds = new Rectangle((parent?.ScreenBounds.Location ?? int2.Zero) + Bounds.Location, Bounds.Size);

			var childNodes = yaml.NodeWithKeyOrDefault("Children");
			if (childNodes != null)
				foreach (var child in childNodes.Value.Nodes)
					children.Add(new LaidOutWidget(child, this, window, substitutions));
		}

		/// <summary>
		/// Lays out <paramref name="key"/>, at the top of the fixture <paramref name="fixture"/>, as a window that the UI's
		/// root opens, with the <paramref name="substitutions"/> that the logic which opens it gives, if any.
		/// </summary>
		public static LaidOutWidget Load(string fixture, string key, WindowLayout window, IReadOnlyDictionary<string, int> substitutions = null)
		{
			return new LaidOutWidget(TopLevelNode(fixture, key), null, window, substitutions ?? NoSubstitutions);
		}

		/// <summary>Lays out <paramref name="key"/>, at the top of <paramref name="fixture"/>, inside this widget, as a logic that loads it here.</summary>
		public LaidOutWidget LoadInside(string fixture, string key, WindowLayout window)
		{
			return new LaidOutWidget(TopLevelNode(fixture, key), this, window, NoSubstitutions);
		}

		static MiniYamlNode TopLevelNode(string fixture, string key)
		{
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", fixture);
			return MiniYaml.FromFile(path).Single(n => n.Key == key);
		}

		public string Id => Key[(Key.IndexOf('@') + 1)..];

		public string Type => Key[..Key.IndexOf('@')];

		public IReadOnlyList<LaidOutWidget> Children => children;

		/// <summary>The ids of the widget and of those it stands in, from the outermost down, joined by slashes.</summary>
		public string IdPath => string.Join("/", SelfAndAncestors().Reverse().Select(w => w.Id));

		/// <summary>The value of the widget's field <paramref name="name"/>, or null where it has none.</summary>
		public string Field(string name)
		{
			return yaml.NodeWithKeyOrDefault(name)?.Value.Value;
		}

		/// <summary>The value of the argument <paramref name="name"/> that the widget gives its logics, or null where it gives none.</summary>
		public string LogicArgument(string name)
		{
			return yaml.NodeWithKeyOrDefault("Logic")?.Value.NodeWithKeyOrDefault(name)?.Value.Value;
		}

		/// <summary>Whether <paramref name="logic"/> is one of the widget's logics.</summary>
		public bool HasLogic(string logic)
		{
			return Field("Logic")?.Split(',').Any(l => l.Trim() == logic) ?? false;
		}

		/// <summary>The widgets inside this one, each before those inside it.</summary>
		public IEnumerable<LaidOutWidget> Descendants()
		{
			return children.SelectMany(c => c.Descendants().Prepend(c));
		}

		/// <summary>The widget and those it stands in, from itself out.</summary>
		public IEnumerable<LaidOutWidget> SelfAndAncestors()
		{
			for (var widget = this; widget != null; widget = widget.Parent)
				yield return widget;
		}

		/// <summary>The one widget inside this one at <paramref name="path"/>: ids, each of a widget inside the one before, joined by slashes.</summary>
		public LaidOutWidget Get(string path)
		{
			var widget = this;
			foreach (var id in path.Split('/'))
			{
				var matches = widget.Descendants().Where(w => w.Id == id).ToList();
				Assert.That(matches, Has.Count.EqualTo(1), $"the widgets with the id {id} inside {widget.Key}");
				widget = matches[0];
			}

			return widget;
		}

		int Evaluate(string field, IReadOnlyDictionary<string, int> variables)
		{
			var value = Field(field);
			if (value == null)
				return 0;

			var expression = new IntegerExpression(value);
			var unknown = expression.Variables.Where(v => !variables.ContainsKey(v));
			Assert.That(unknown, Is.Empty, $"the variables of {Key}'s {field}, `{value}`, that the layout doesn't have");
			return expression.Evaluate(variables);
		}

		public override string ToString()
		{
			return $"{Key} at {ScreenBounds}";
		}
	}
}
