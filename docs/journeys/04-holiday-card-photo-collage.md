# Create a holiday card photo collage

Current IconEvolver screens are followed by the preserved original walkthrough. Build a named list of four winter images, arrange their order, preview a 7 by 5 inch greeting card front, and export PNG and JPEG print files with provenance. The example uses newly generated photographic illustrations so no family photographs are needed.

## Journey sequence

1. Open the existing holiday image list in IconEvolver
2. Preview a holiday collage in the renamed app
3. Open My images
4. Create a named image list
5. Add selected images
6. Review the four-image sequence
7. Change the order
8. Understand the collage editor
9. Choose a greeting card print target
10. Review A7 dimensions and layout
11. Confirm permission and preview
12. Choose where to export
13. Confirm successful export
14. Keep print files and provenance together

Updated 19 December 2026. Current IconEvolver 0.7.2 captures precede preserved historical screenshots. The account is IconEvolverUser; the catalog repository is IconEvolver-Community. The new HTTPS portal and existing OAuth client callback are live, and owner sign-in was verified. Historical screenshots retain their original hostname and branding.
Captured in the real IconPress 0.6.0-M6 Windows app on 18 December 2026. All screens are real session captures.
The three supporting generation calls used the source application service; list creation, ordering, preview and export were performed through the Windows UI.

## 1. Open the existing holiday image list in IconEvolver

My Images retains the four-scene holiday list and its order. Select the list, review the sequence, then choose Create collage.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Open the existing holiday image list in IconEvolver](screenshots/current-072-library.jpg)

## 2. Preview a holiday collage in the renamed app

Choose a print target, dimensions, layout, fit and spacing. Confirm permission to combine the existing journey artwork and preview locally. This current capture uses the four-scene list; no AI call is required for composition.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Preview a holiday collage in the renamed app](screenshots/current-072-collage.jpg)

## 3. Open My images

Four winter scenes are saved in My Images. These are AI-generated photographic illustrations, not personal photographs. The cabin was created through the UI in journey 2; three supporting images were generated through the same application service with owner-authorized paid calls. Prompts and actual model records are included in source/supporting-generation-prompts.json.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Open My images](screenshots/40-collage-library.jpg)

## 4. Create a named image list

Click New in Image lists and name the list Journey Demo - Holiday Card. The list keeps references to your saved images and their order.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Create a named image list](screenshots/41-collage-list-name.jpg)

## 5. Add selected images

Select a holiday image on the left, then click Add selected images. Repeat for the other three. This screenshot shows Holiday Lantern added as the first image.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Add selected images](screenshots/42-collage-add-photo.jpg)

## 6. Review the four-image sequence

All four images now appear on the right: Lantern, Village, Pines, Cabin. The numbered list determines collage cell order.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Review the four-image sequence](screenshots/43-collage-four-photos.jpg)

## 7. Change the order

Select Cabin in the right-hand list and click Move up once. The final sequence is Lantern, Village, Cabin, Pines. Click Create collage.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Change the order](screenshots/44-collage-reordered.jpg)

## 8. Understand the collage editor

The initial preview shows numbered placeholders. Choose print dimensions, layout, image fit and white spacing before rendering. These local layout operations do not make paid AI calls.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Understand the collage editor](screenshots/45-collage-editor.jpg)

## 9. Choose a greeting card print target

Open Print target and select Greeting card A7 front. Photo/frame sizes and other print targets also appear in this menu.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Choose a greeting card print target](screenshots/46-collage-print-target.jpg)

## 10. Review A7 dimensions and layout

A7 front sets 7 by 5 inches, 2100 by 1500 pixels at 300 DPI. This example uses the four-image 2 by 2 grid, Fill cells (crop), and 0.1 inch white spacing. It creates front artwork, not a folded-card interior or envelope.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Review A7 dimensions and layout](screenshots/47-collage-a7-settings.jpg)

## 11. Confirm permission and preview

Confirm you have permission to combine the images, then click Preview collage. Inspect all four cells for cropping and order. The bright aurora cabin appears third after the reorder. No greeting-text editor is present in this version; add typography later in your print-design tool if desired.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Confirm permission and preview](screenshots/48-collage-preview.jpg)

## 12. Choose where to export

Click Export PNG + JPEG, then select a parent folder. The app creates a new dated IconPress folder inside it. Here the parent is the project output folder.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Choose where to export](screenshots/49-collage-export-location.jpg)

## 13. Confirm successful export

The status reports collage.png, collage.jpg and provenance saved. Open export folder becomes available. The saved image is 2100 by 1500 pixels with 300 DPI metadata.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Confirm successful export](screenshots/50-collage-exported.jpg)

## 14. Keep print files and provenance together

Open export folder shows both images, PRINT_README.txt, provenance.json and SHA256SUMS.json. The provenance records dimensions, ordered sources, layout and generation origins. Check your printer bleed and safe-area requirements before ordering a card.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Keep print files and provenance together](screenshots/51-collage-export-files.jpg)

## Sources and capture notes

Current native captures: IconEvolver 0.7.2 on Windows, 19 December 2026. All are real application screenshots; no image pixels or success states were fabricated. Prior PDFs and specification are archived in output/journey-history-2026-12-18/.
App capture: IconPress 0.6.0-M6, Windows; 18 December 2026.
Generated source prompts and actual model records: source/supporting-generation-prompts.json.
Live print export: output/IconPress-20261218-151309-7bb0006a.
Implementation: src/iconevolver/clients/windows/collage_window.py and src/iconevolver/services/collage.py.
Four generated scenes: Holiday Lantern, Winter Village, Winter Cabin and Snowy Pines.
The documentation ZIP includes the real print export as examples/holiday-card.
