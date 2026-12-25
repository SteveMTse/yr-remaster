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
using System.Globalization;
using System.Linq;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The control groups that a finger uses for the keys 1 to 0 (docs/design/touch-input.md): a strip of keys, where a
	/// tap selects a group, a double tap also shows it and a hold makes the selection that group. On the closed iPhone
	/// Duo a Groups button opens them in a pad instead, which folds after a pick; there a second tap on the group that is
	/// the selection shows it (D-300). One logic keeps both, which a foldable iPhone swaps as it opens and closes.
	/// </summary>
	public class ControlGroupStripLogic : ChromeLogic, INotifyRelayout
	{
		// The pad's keys stand in rows of five, 1 to 5 above 6 to 0 as on a keyboard.
		const int PadColumns = 5;

		readonly World world;
		readonly WorldRenderer worldRenderer;
		readonly int[] unitCounts;
		readonly Widget groups;
		readonly Widget padKeys;
		readonly int spacing;
		readonly List<(ButtonWidget Button, Action Use)> otherFlyouts = new();
		readonly CachedTransform<int, string> groupsInUseText = new(count => count.ToString(NumberFormatInfo.CurrentInfo));
		bool foldsGroups;
		bool padOpen;
		bool stripShown = true;
		int groupsInUse;

		[ObjectCreator.UseCtor]
		public ControlGroupStripLogic(Widget widget, World world, WorldRenderer worldRenderer, Dictionary<string, MiniYaml> logicArgs)
		{
			this.world = world;
			this.worldRenderer = worldRenderer;
			spacing = logicArgs.TryGetValue("Spacing", out var entry) ? FieldLoader.GetValue<int>("Spacing", entry.Value) : 4;

			var strip = widget.Get("STRIP");
			groups = strip.Get("GROUPS");
			var stripKey = groups.Get<ControlGroupButtonWidget>("GROUP_TEMPLATE");
			groups.RemoveChild(stripKey);

			var pad = widget.Get("PAD");
			padKeys = pad.Get("PAD_KEYS");
			var padKey = padKeys.Get<ControlGroupButtonWidget>("PAD_KEY_TEMPLATE");
			padKeys.RemoveChild(padKey);

			var labels = world.ControlGroups.Groups;
			unitCounts = new int[labels.Length];
			for (var i = 0; i < labels.Length; i++)
			{
				// Each key's lambdas keep their own group: a for loop's variable is one for all of them.
				var group = i;
				var key = Key(stripKey, group, labels[i]);
				key.OnClick = () => world.ControlGroups.SelectControlGroup(group);
				key.OnDoubleClick = () =>
				{
					world.ControlGroups.SelectControlGroup(group);
					worldRenderer.Viewport.Center(world.ControlGroups.GetActorsInControlGroup(group));
				};

				key.OnRightClick = () => world.ControlGroups.CreateControlGroup(group);
				groups.AddChild(key);

				var onPad = Key(padKey, group, labels[i]);
				onPad.OnClick = () => PickFromPad(group);
				onPad.OnRightClick = () =>
				{
					world.ControlGroups.CreateControlGroup(group);
					padOpen = false;
				};

				padKeys.AddChild(onPad);
			}

			PlaceKeys();

			groups.IsVisible = () => stripShown;
			var fold = strip.Get<ButtonWidget>("FOLD");
			fold.GetText = () => stripShown ? "<" : ">";
			fold.OnClick = () => stripShown = !stripShown;

			var safeArea = WindowLayout.Current.SafeArea;
			foldsGroups = FoldsGroups(safeArea.Width, safeArea.Height);
			strip.IsVisible = () => !foldsGroups;
			pad.IsVisible = () => foldsGroups && padOpen;
			var holder = widget.Get("GROUPS_BUTTON_HOLDER");
			holder.IsVisible = () => foldsGroups;
			SetUpGroupsButton(holder.Get<ButtonWidget>("GROUPS_BUTTON"));

			// The pad opens where the other flyouts do: opening either folds the other.
			if (logicArgs.TryGetValue("OtherFlyouts", out var others))
			{
				foreach (var id in FieldLoader.GetValue<string[]>("OtherFlyouts", others.Value))
				{
					var other = Ui.Root.GetOrNull<ButtonWidget>(id);
					if (other == null)
						continue;

					var use = other.OnClick;
					other.OnClick = () =>
					{
						use();
						padOpen = false;
					};

					otherFlyouts.Add((other, use));
				}
			}
		}

		/// <summary>Whether a screen of <paramref name="width"/> by <paramref name="height"/>, in the UI's units, folds the
		/// groups into the pad: a compact screen under 700 wide, as the closed iPhone Duo's is (D-287).</summary>
		public static bool FoldsGroups(int width, int height)
		{
			return CompactScreen.IsCompact(height) && width < CompactScreen.NarrowWidth;
		}

		/// <summary>How many groups hold units, which the Groups button shows.</summary>
		public static int GroupsInUse(IReadOnlyList<int> unitCounts)
		{
			var inUse = 0;
			foreach (var count in unitCounts)
				if (count > 0)
					inUse++;

			return inUse;
		}

		/// <summary>Whether a tap on a group's key on the pad shows the group too: where the <paramref name="selection"/>
		/// is already the <paramref name="group"/>, as the first tap leaves it, and the group holds units.</summary>
		public static bool ShowsGroup(IReadOnlyCollection<uint> selection, IReadOnlyCollection<uint> group)
		{
			return group.Count > 0 && selection.Count == group.Count && group.All(selection.Contains);
		}

		/// <summary>Where the pad's key of <paramref name="group"/> stands among the keys of <paramref name="key"/>'s size,
		/// <paramref name="gap"/> apart: in rows of five from the top left.</summary>
		public static int2 PadPlace(int group, Size key, int gap)
		{
			return new int2(group % PadColumns * (key.Width + gap), group / PadColumns * (key.Height + gap));
		}

		void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
		{
			PlaceKeys();

			// A Duo that opens or folds swaps the strip and the button, with the pad folded.
			var folds = FoldsGroups(after.SafeArea.Width, after.SafeArea.Height);
			if (folds != foldsGroups)
				padOpen = false;

			foldsGroups = folds;
		}

		ControlGroupButtonWidget Key(ControlGroupButtonWidget template, int group, string label)
		{
			var key = (ControlGroupButtonWidget)template.Clone();
			key.GetText = () => label;
			key.GetUnitCount = () => unitCounts[group];
			key.IsHighlighted = () => unitCounts[group] > 0;
			return key;
		}

		void SetUpGroupsButton(ButtonWidget button)
		{
			button.IsHighlighted = () => padOpen;
			button.OnClick = TogglePad;

			// Its label takes the ink of its icon, dark while the open pad makes the button amber.
			var icon = button.Get<LineIconWidget>("ICON");
			var label = button.Get<LabelWidget>("LABEL");
			var light = label.TextColor;
			label.GetColor = () => padOpen ? icon.DarkColor : light;

			var badge = button.Get("BADGE");
			badge.IsVisible = () => groupsInUse > 0;
			badge.Get<LabelWidget>("COUNT").GetText = () => groupsInUseText.Update(groupsInUse);
			button.Get<ImageWidget>("CHEVRON").GetImageName = () => padOpen ? "chevron-up" : "chevron-down";
		}

		void TogglePad()
		{
			padOpen = !padOpen;
			if (!padOpen)
				return;

			foreach (var (button, use) in otherFlyouts)
				if (button.IsHighlighted())
					use();
		}

		// A tap selects the group and folds the pad. Where the group is already the selection, which a first tap leaves,
		// it shows the group too: the strip's double tap, which a pad that folds after each pick can't take.
		void PickFromPad(int group)
		{
			var actors = world.ControlGroups.GetActorsInControlGroup(group).ToList();
			var selection = world.Selection.Actors.Select(a => a.ActorID).ToHashSet();
			var shows = ShowsGroup(selection, actors.ConvertAll(a => a.ActorID));
			world.ControlGroups.SelectControlGroup(group);
			if (shows)
				worldRenderer.Viewport.Center(actors);

			padOpen = false;
		}

		// The strip's keys in a row from where the template stands, each as wide as the layout makes it; the pad's in
		// rows of five, as far apart as the width of the pad's keys leaves them. A relayout puts each back where its
		// template stands.
		void PlaceKeys()
		{
			var x = groups.Children.Count > 0 ? groups.Children[0].Bounds.X : 0;
			foreach (var key in groups.Children)
			{
				key.Bounds.X = x;
				x += key.Bounds.Width + spacing;
			}

			groups.Bounds.Width = x - spacing;

			if (padKeys.Children.Count == 0)
				return;

			var first = padKeys.Children[0].Bounds;
			var size = new Size(first.Width, first.Height);
			var gap = (padKeys.Bounds.Width - PadColumns * size.Width) / (PadColumns - 1);
			for (var group = 0; group < padKeys.Children.Count; group++)
			{
				var place = PadPlace(group, size, gap);
				padKeys.Children[group].Bounds.X = place.X;
				padKeys.Children[group].Bounds.Y = place.Y;
			}
		}

		// Once a tick rather than in every frame's drawing, as the groups' query allocates.
		public override void Tick()
		{
			for (var i = 0; i < unitCounts.Length; i++)
				unitCounts[i] = UnitCount(i);

			groupsInUse = GroupsInUse(unitCounts);
		}

		int UnitCount(int group)
		{
			var count = 0;
			foreach (var _ in world.ControlGroups.GetActorsInControlGroup(group))
				count++;

			return count;
		}
	}
}
