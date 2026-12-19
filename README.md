# Universal AutoTyper

Choose **Settings → Appearance → Light** or **Dark** to change the app's colors immediately. Your choice is saved on the computer.

## Read a visible MPF panel with OCR

Open MPF, then choose **Dashboard → Read screen region (OCR)**. After confirming, drag a rectangle around only the left information panel and release the mouse. Review the recognized text and parsed values before creating the sequence. You can edit the source and click **Parse source text** again.

OCR runs locally using Windows' installed OCR languages. Keep passwords, tokens and unrelated information outside the selection. Only visible text inside the selected region can be read. Scroll and repeat for additional sections. Review spelling, dates and field order before typing. Windows accessibility reading remains available as **Read left panel**.

If MPF is missing from the destination list, open MPF and choose **Dashboard → Pick window on screen**. Move the pointer over MPF within five seconds and leave it there. AutoTyper selects the top-level window under the pointer. Confirm it before starting. Windows may still restrict input across privilege levels or secure desktops.

## Download for Windows 11

Download [UniversalAutoTyper.exe](https://github.com/Venkateshvenki123/Universaltyper/raw/refs/heads/main/downloads/UniversalAutoTyper.exe), save it to your laptop and open it. No Python installation is required.

The executable is unsigned. Windows may display a SmartScreen warning. Verify the source and follow your organization's security policy before running it.

SHA-256: `1DED554AB379A7A646A5C405BD4228EBCBABFABEBA8C2355B26925EB78278E1C`

A Windows 11 desktop application for entering saved sequences through Windows SendInput. No clipboard is used for delivery.

## Install

Install 64-bit Python 3.12 or newer with the Windows Python launcher. In PowerShell, open this directory and run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Use your installed Python version in place of 3.12 if needed. The packaged executable can also be launched directly from `dist\UniversalAutoTyper.exe` after building.

## Use

1. Open Sequence editor and enter a profile name and template name.
2. Add fields in order. Choose Tab, Enter, an arrow key or None for navigation after each field. The last field has no navigation key sent.
3. Save the template. Saved templates can be opened, deleted, imported and exported from the templates page. Use New to create another template.
4. On Dashboard refresh the window list, select the intended destination and start. Confirm the destination, then focus the first field in that window during the countdown.
5. The default global emergency stop is Ctrl+Alt+F12 while automation is active. Ctrl+Alt+F11 toggles pause and resume. Settings control speed, delay, countdown and both shortcuts. Switching focus away from the target stops the run.

## Reading a left information panel

On Dashboard choose Read left panel, then hover over the source text during the five-second delay. Windows UI Automation must expose the text as a single accessible element. Review the parsed values and deselect any fields you do not need. The application copies values as shown and makes no demographic inferences. If the software does not expose the panel text, use Enter panel text manually with one `Label: Value` per line.

The review creates a Tab-separated sequence in source order. Confirm the destination order, dropdown behavior and date format in Sequence editor before starting. Focus the first included destination field during the countdown. Skipped or prefilled destination fields may require changing navigation keys or splitting the sequence. Avoid reading passwords or tokens. Personal information remains in memory until you save a template.

Enter and line breaks can submit forms. The application asks for confirmation when the sequence contains Enter. Use only with applications and data you are authorized to automate. It cannot bypass security restrictions, CAPTCHAs or elevated application boundaries. Do not enter passwords or authentication tokens.

## Storage and limitations

Templates are encrypted with Windows DPAPI for the current Windows account and stored in `%LOCALAPPDATA%\UniversalAutoTyper\data.sqlite3`. Settings and history are local. History contains status and time, without field contents. JSON exports are plaintext and should be protected. DPAPI does not protect against software running as your account.

The engine checks foreground window identity and process ID before sending each character and navigation key. A focus change can still occur between a check and a Windows input event. Windows may reject SendInput, in which case the run stops. Some applications silently discard input or do not support Unicode packets. The application cannot reliably detect such behavior or verify field contents, so completion reports only that keystrokes were sent. Verify the destination manually. Keyboard simulation is subject to Windows integrity levels and target application policies.

## Test and build

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\build.ps1
```

The executable is generated in `dist`. Build on Windows for Windows. The executable is unsigned and may trigger Windows SmartScreen. For an end-to-end check, use a disposable Notepad document and a single short field. Select Notepad, focus its editor during the countdown and verify the text manually. Test stopping with the configured shortcut and changing focus during a longer run.
