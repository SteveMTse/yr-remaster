#!/bin/sh
# Helper script used to check and update engine dependencies
# This should not be called manually

command -v curl >/dev/null 2>&1 || command -v wget > /dev/null 2>&1 || { echo >&2 "The OpenRA mod SDK requires curl or wget."; exit 1; }
if command -v python3 >/dev/null 2>&1; then
	PYTHON="python3"
else
	command -v python >/dev/null 2>&1 || { echo >&2 "The OpenRA mod SDK requires python."; exit 1; }
	PYTHON="python"
fi

require_variables() {
	missing=""
	for i in "$@"; do
		eval check="\$$i"
		[ -z "${check}" ] && missing="${missing}   ${i}\n"
	done
	if [ ! -z "${missing}" ]; then
		# The SDK relies on sh's echo expanding the \n in this message and in ${missing}.
		# shellcheck disable=SC2028
		echo "Required mod.config variables are missing:\n${missing}Repair your mod.config (or user.config) and try again."
		exit 1
	fi
}

TEMPLATE_LAUNCHER=$(${PYTHON} -c "import os; print(os.path.realpath('$0'))")
TEMPLATE_ROOT=$(dirname "${TEMPLATE_LAUNCHER}")

# shellcheck source=mod.config
. "${TEMPLATE_ROOT}/mod.config"

if [ -f "${TEMPLATE_ROOT}/user.config" ]; then
	# user.config is optional and never committed, so shellcheck usually has no file to follow.
	# shellcheck disable=SC1091
	# shellcheck source=user.config
	. "${TEMPLATE_ROOT}/user.config"
fi

require_variables "MOD_ID" "ENGINE_VERSION" "ENGINE_DIRECTORY"

ENGINE_PATCH_DIRECTORY="${TEMPLATE_ROOT}/engine-patches"

# Names and checksums of our engine patches, in the order they are applied.
# The engine directory keeps the list of the set it was patched with in its PATCHES file.
engine_patch_stamp() {
	for PATCH_FILE in "${ENGINE_PATCH_DIRECTORY}"/*.patch; do
		[ -f "${PATCH_FILE}" ] || continue
		echo "$(basename "${PATCH_FILE}") $(cksum < "${PATCH_FILE}")"
	done
}

# Applies every patch to a freshly extracted engine, checking each one fully before changing a file.
apply_engine_patches() {
	for PATCH_FILE in "${ENGINE_PATCH_DIRECTORY}"/*.patch; do
		[ -f "${PATCH_FILE}" ] || continue
		echo "Applying engine patch $(basename "${PATCH_FILE}")."
		if ! patch -d "${ENGINE_DIRECTORY}" -p1 -N -s -t --dry-run -i "${PATCH_FILE}" ||
			! patch -d "${ENGINE_DIRECTORY}" -p1 -N -s -t -i "${PATCH_FILE}"; then
			echo >&2 "Engine patch $(basename "${PATCH_FILE}") does not apply to engine version ${ENGINE_VERSION}."
			exit 1
		fi
	done

	engine_patch_stamp > "${ENGINE_DIRECTORY}/PATCHES"
}

CURRENT_ENGINE_VERSION=$(cat "${ENGINE_DIRECTORY}/VERSION" 2> /dev/null)
CURRENT_ENGINE_PATCHES=$(cat "${ENGINE_DIRECTORY}/PATCHES" 2> /dev/null)
ENGINE_PATCHES=$(engine_patch_stamp)

if [ -f "${ENGINE_DIRECTORY}/VERSION" ] && [ "${CURRENT_ENGINE_VERSION}" = "${ENGINE_VERSION}" ] && [ "${CURRENT_ENGINE_PATCHES}" = "${ENGINE_PATCHES}" ]; then
	exit 0
fi

if [ "${AUTOMATIC_ENGINE_MANAGEMENT}" = "True" ]; then
	require_variables "AUTOMATIC_ENGINE_SOURCE" "AUTOMATIC_ENGINE_EXTRACT_DIRECTORY" "AUTOMATIC_ENGINE_TEMP_ARCHIVE_NAME"

	if [ "${CURRENT_ENGINE_VERSION}" = "${ENGINE_VERSION}" ]; then
		echo "The engine patches have changed, so engine version ${ENGINE_VERSION} is fetched again."
	else
		echo "OpenRA engine version ${ENGINE_VERSION} is required."
	fi

	if [ -d "${ENGINE_DIRECTORY}" ]; then
		if [ "${CURRENT_ENGINE_VERSION}" != "" ]; then
			echo "Deleting engine version ${CURRENT_ENGINE_VERSION}."
		else
			echo "Deleting existing engine (unknown version)."
		fi

		rm -rf "${ENGINE_DIRECTORY}"
	fi

	echo "Downloading engine..."
	if command -v curl > /dev/null 2>&1; then
		curl -s -L -o "${AUTOMATIC_ENGINE_TEMP_ARCHIVE_NAME}" -O "${AUTOMATIC_ENGINE_SOURCE}" || exit 3
	else
		wget -cq "${AUTOMATIC_ENGINE_SOURCE}" -O "${AUTOMATIC_ENGINE_TEMP_ARCHIVE_NAME}" || exit 3
	fi

	# Github zipballs package code with a top level directory named based on the refspec
	# Extract to a temporary directory and then move the subdir to our target location
	REFNAME=$(unzip -qql "${AUTOMATIC_ENGINE_TEMP_ARCHIVE_NAME}" | head -n1 | tr -s ' ' | cut -d' ' -f5-)

	rm -rf "${AUTOMATIC_ENGINE_EXTRACT_DIRECTORY}"
	mkdir "${AUTOMATIC_ENGINE_EXTRACT_DIRECTORY}"
	unzip -qq -d "${AUTOMATIC_ENGINE_EXTRACT_DIRECTORY}" "${AUTOMATIC_ENGINE_TEMP_ARCHIVE_NAME}"
	mv "${AUTOMATIC_ENGINE_EXTRACT_DIRECTORY}/${REFNAME}" "${ENGINE_DIRECTORY}"
	rmdir "${AUTOMATIC_ENGINE_EXTRACT_DIRECTORY}"
	rm "${AUTOMATIC_ENGINE_TEMP_ARCHIVE_NAME}"

	apply_engine_patches

	echo "Compiling engine..."
	cd "${ENGINE_DIRECTORY}" || exit 1
	make version VERSION="${ENGINE_VERSION}"
	exit 0
fi

echo "Automatic engine management is disabled."
echo "Please manually update the engine to version ${ENGINE_VERSION}, apply the patches in engine-patches/ and list them in ${ENGINE_DIRECTORY}/PATCHES (see engine-patches/README.md)."
exit 1

