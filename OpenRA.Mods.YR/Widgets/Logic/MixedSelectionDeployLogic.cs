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
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Has the deploy button deploy a selection's undeployed units first, as the original does, where the engine's
	/// command bar toggles each unit: a group of which some had deployed would swap, and never stand deployed together.
	/// List it after <c>CommandBarLogic</c> on the same widget, whose click it takes over for a mixed selection only.
	/// </summary>
	public class MixedSelectionDeployLogic : ChromeLogic
	{
		readonly World world;

		// Ticks left of the button's flash for a press that this logic gave the orders of, as the engine's own.
		int highlighted;

		[ObjectCreator.UseCtor]
		public MixedSelectionDeployLogic(Widget widget, World world, Dictionary<string, MiniYaml> logicArgs)
		{
			this.world = world;

			// The command bar's own argument, which the engine reads for its buttons.
			var highlightOnButtonPress = logicArgs.TryGetValue("HighlightOnButtonPress", out var entry)
				&& FieldLoader.GetValue<bool>("HighlightOnButtonPress", entry.Value);

			var button = widget.GetOrNull<ButtonWidget>("DEPLOY");
			if (button == null)
				return;

			// The key's press calls the click too, so both go through here. A queued press goes to the engine: its
			// orders act on the states the units will be in by then, which a toggle's state now doesn't tell.
			var engineClick = button.OnClick;
			button.OnClick = () =>
			{
				if (Game.GetModifierKeys().HasModifier(Modifiers.Shift) || !DeployOnlyTheUndeployed())
					engineClick();
				else if (highlightOnButtonPress)
					highlighted = 2;
			};

			var engineHighlighted = button.IsHighlighted;
			button.IsHighlighted = () => highlighted > 0 || engineHighlighted();
		}

		public override void Tick()
		{
			if (highlighted > 0)
				highlighted--;

			base.Tick();
		}

		/// <summary>Gives the deploy orders of a mixed selection and returns true, or returns false for any other.</summary>
		bool DeployOnlyTheUndeployed()
		{
			var deploys = world.Selection.Actors
				.Where(a => a.Owner.IsCommandedBy(world.LocalPlayer) && a.IsInWorld && !a.IsDead)
				.SelectMany(a => a.TraitsImplementing<IIssueDeployOrder>().Select(d => new TraitPair<IIssueDeployOrder>(a, d)))
				.Where(p => p.Trait.CanIssueDeployOrder(p.Actor, false))
				.ToList();

			var chosen = Choose(deploys.ConvertAll(p => Classify(p.Trait)));
			if (chosen == null)
				return false;

			var orders = chosen
				.Select(i => deploys[i].Trait.IssueDeployOrder(deploys[i].Actor, false))
				.Where(o => o != null)
				.ToArray();

			foreach (var o in orders)
				world.IssueOrder(o);

			orders.PlayVoiceForOrders();
			return true;
		}

		/// <summary>
		/// Which of a selection's deploy orders to give: where its toggles would both deploy some units and undeploy
		/// others, every order but those that undeploy; otherwise null, for the engine's own button to give them all.
		/// What isn't a toggle, as a transport's unloading or an aircraft's return, never makes a selection mixed.
		/// </summary>
		public static IReadOnlyList<int> Choose(IReadOnlyList<DeployToggle> toggles)
		{
			if (!toggles.Contains(DeployToggle.Deploys) || !toggles.Contains(DeployToggle.Undeploys))
				return null;

			return Enumerable.Range(0, toggles.Count).Where(i => toggles[i] != DeployToggle.Undeploys).ToList();
		}

		/// <summary>
		/// What the deploy order does to the unit: only the engine's toggle deploys or undeploys it, and it undeploys a
		/// unit that has deployed or will have by the time the order is carried out.
		/// </summary>
		public static DeployToggle Classify(IIssueDeployOrder deploy)
		{
			return deploy is GrantConditionOnDeploy toggle ? Classify(toggle.DeployState) : DeployToggle.None;
		}

		public static DeployToggle Classify(DeployState state)
		{
			return state == DeployState.Deployed || state == DeployState.Deploying ? DeployToggle.Undeploys : DeployToggle.Deploys;
		}
	}

	/// <summary>What a unit's deploy order does with its deploy toggle, if it has one.</summary>
	public enum DeployToggle
	{
		/// <summary>The order isn't a toggle's: a transport's unloading, say, or an aircraft's return.</summary>
		None,
		Deploys,
		Undeploys
	}
}
