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

namespace OpenRA.Mods.YR.UtilityCommands
{
	public sealed class ListPackageCommand : IUtilityCommand
	{
		string IUtilityCommand.Name => "--list-package";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length == 2;
		}

		[Desc("PACKAGE", "List the files the engine can name inside a package, one per line, sorted.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			var name = args[1];

			IReadOnlyPackage package;
			try
			{
				package = utility.ModData.ModFiles.OpenPackage(name);
			}
			catch (FileNotFoundException e)
			{
				throw new InvalidOperationException($"Not a package the mod can open: {name}", e);
			}

			if (package == null)
				throw new InvalidOperationException($"Not a package the mod can open: {name}");

			using (package)
				WriteContents(package, Console.Out);
		}

		public static void WriteContents(IReadOnlyPackage package, TextWriter output)
		{
			// Contents may be a lazy sequence, so enumerate it exactly once.
			var names = new List<string>(package.Contents);
			names.Sort(StringComparer.Ordinal);

			foreach (var name in names)
				output.WriteLine(name);
		}
	}
}
