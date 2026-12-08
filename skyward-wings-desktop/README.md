# Skyward Wings 3D — Windows Desktop

This folder contains the desktop wrapper used by the GitHub Actions workflow.

## Build
Open the repository's **Actions** tab and run **Build Skyward Wings 3D for Windows**.
The workflow downloads the original game source archive attached to Issue #4, builds the Vite app, packages it with Electron, and uploads the Windows installer and portable EXE as an Actions artifact.

## Output
- Windows installer (NSIS)
- Portable Windows EXE

The game assets and Three.js runtime are bundled into the application. The game itself does not need Node.js installed on the target computer. Internet is only useful for optional external fonts.
