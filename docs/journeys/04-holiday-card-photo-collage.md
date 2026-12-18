# Create a holiday card photo collage

Build a named list of four winter images, arrange their order, preview a 7 by 5 inch greeting card front, and export PNG and JPEG print files with provenance. The example uses newly generated photographic illustrations so no family photographs are needed.

## Journey sequence

1. Open My images
2. Create a named image list
3. Add selected images
4. Review the four-image sequence
5. Change the order
6. Understand the collage editor
7. Choose a greeting card print target
8. Review A7 dimensions and layout
9. Confirm permission and preview
10. Choose where to export
11. Confirm successful export
12. Keep print files and provenance together

Captured in the real IconPress 0.6.0-M6 Windows app on 18 December 2026. All screens are real session captures.
The three supporting generation calls used the source application service; list creation, ordering, preview and export were performed through the Windows UI.

## 1. Open My images

Four winter scenes are saved in My Images. These are AI-generated photographic illustrations, not personal photographs. The cabin was created through the UI in journey 2; three supporting images were generated through the same application service with owner-authorized paid calls. Prompts and actual model records are included in source/supporting-generation-prompts.json.

![Open My images](screenshots/40-collage-library.jpg)

## 2. Create a named image list

Click New in Image lists and name the list Journey Demo - Holiday Card. The list keeps references to your saved images and their order.

![Create a named image list](screenshots/41-collage-list-name.jpg)

## 3. Add selected images

Select a holiday image on the left, then click Add selected images. Repeat for the other three. This screenshot shows Holiday Lantern added as the first image.

![Add selected images](screenshots/42-collage-add-photo.jpg)

## 4. Review the four-image sequence

All four images now appear on the right: Lantern, Village, Pines, Cabin. The numbered list determines collage cell order.

![Review the four-image sequence](screenshots/43-collage-four-photos.jpg)

## 5. Change the order

Select Cabin in the right-hand list and click Move up once. The final sequence is Lantern, Village, Cabin, Pines. Click Create collage.

![Change the order](screenshots/44-collage-reordered.jpg)

## 6. Understand the collage editor

The initial preview shows numbered placeholders. Choose print dimensions, layout, image fit and white spacing before rendering. These local layout operations do not make paid AI calls.

![Understand the collage editor](screenshots/45-collage-editor.jpg)

## 7. Choose a greeting card print target

Open Print target and select Greeting card A7 front. Photo/frame sizes and other print targets also appear in this menu.

![Choose a greeting card print target](screenshots/46-collage-print-target.jpg)

## 8. Review A7 dimensions and layout

A7 front sets 7 by 5 inches, 2100 by 1500 pixels at 300 DPI. This example uses the four-image 2 by 2 grid, Fill cells (crop), and 0.1 inch white spacing. It creates front artwork, not a folded-card interior or envelope.

![Review A7 dimensions and layout](screenshots/47-collage-a7-settings.jpg)

## 9. Confirm permission and preview

Confirm you have permission to combine the images, then click Preview collage. Inspect all four cells for cropping and order. The bright aurora cabin appears third after the reorder. No greeting-text editor is present in this version; add typography later in your print-design tool if desired.

![Confirm permission and preview](screenshots/48-collage-preview.jpg)

## 10. Choose where to export

Click Export PNG + JPEG, then select a parent folder. The app creates a new dated IconPress folder inside it. Here the parent is the project output folder.

![Choose where to export](screenshots/49-collage-export-location.jpg)

## 11. Confirm successful export

The status reports collage.png, collage.jpg and provenance saved. Open export folder becomes available. The saved image is 2100 by 1500 pixels with 300 DPI metadata.

![Confirm successful export](screenshots/50-collage-exported.jpg)

## 12. Keep print files and provenance together

Open export folder shows both images, PRINT_README.txt, provenance.json and SHA256SUMS.json. The provenance records dimensions, ordered sources, layout and generation origins. Check your printer bleed and safe-area requirements before ordering a card.

![Keep print files and provenance together](screenshots/51-collage-export-files.jpg)

## Sources and capture notes

App capture: IconPress 0.6.0-M6, Windows; 18 December 2026.
Generated source prompts and actual model records: source/supporting-generation-prompts.json.
Live print export: output/IconPress-20261218-151309-7bb0006a.
Implementation: src/iconpress/clients/windows/collage_window.py and src/iconpress/services/collage.py.
Four generated scenes: Holiday Lantern, Winter Village, Winter Cabin and Snowy Pines.
The documentation ZIP includes the real print export as examples/holiday-card.
