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

		[ObjectCreator.UseCtor]
		public MixedSelectionDeployLogic(Widget widget, World world)
		{
			this.world = world;

			var button = widget.GetOrNull<ButtonWidget>("DEPLOY");
			if (button == null)
				return;

			// The key's press calls the click too, so both go through here.
			var engineClick = button.OnClick;
			button.OnClick = () =>
			{
				if (!DeployOnlyTheUndeployed(Game.GetModifierKeys().HasModifier(Modifiers.Shift)))
					engineClick();
			};
		}

		/// <summary>Gives the deploy orders of a mixed selection and returns true, or returns false for any other.</summary>
		bool DeployOnlyTheUndeployed(bool queued)
		{
			var deploys = world.Selection.Actors
				.Where(a => a.Owner.IsCommandedBy(world.LocalPlayer) && a.IsInWorld && !a.IsDead)
				.SelectMany(a => a.TraitsImplementing<IIssueDeployOrder>().Select(d => new TraitPair<IIssueDeployOrder>(a, d)))
				.Where(p => p.Trait.CanIssueDeployOrder(p.Actor, queued))
				.ToList();

			var chosen = Choose(deploys.ConvertAll(p => WouldUndeploy(p.Trait)));
			if (chosen == null)
				return false;

			var orders = chosen
				.Select(i => deploys[i].Trait.IssueDeployOrder(deploys[i].Actor, queued))
				.Where(o => o != null)
				.ToArray();

			foreach (var o in orders)
				world.IssueOrder(o);

			orders.PlayVoiceForOrders();
			return true;
		}

		/// <summary>
		/// Which of a selection's deploy orders to give, by whether each would undeploy its unit: only those that don't
		/// when the two kinds are mixed, or null when they aren't, for the engine's own button to give them all.
		/// </summary>
		public static IReadOnlyList<int> Choose(IReadOnlyList<bool> wouldUndeploy)
		{
			if (!wouldUndeploy.Contains(true) || !wouldUndeploy.Contains(false))
				return null;

			return Enumerable.Range(0, wouldUndeploy.Count).Where(i => !wouldUndeploy[i]).ToList();
		}

		/// <summary>
		/// Whether the deploy order takes the unit back: only the engine's toggle does that, once its unit has deployed
		/// or will have by the time the order is carried out.
		/// </summary>
		public static bool WouldUndeploy(IIssueDeployOrder deploy)
		{
			return deploy is GrantConditionOnDeploy toggle && WouldUndeploy(toggle.DeployState);
		}

		public static bool WouldUndeploy(DeployState state)
		{
			return state == DeployState.Deployed || state == DeployState.Deploying;
		}
	}
}
