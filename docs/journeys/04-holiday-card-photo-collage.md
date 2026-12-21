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

Updated 21 December 2026. Screens showing IconEvolver 0.7.2 and actual third-party pages illustrate the workflow. Detailed steps without current captures are provided as text.
The three supporting generation calls used the source application service; list creation, ordering, preview and export were performed through the Windows UI.

## 1. Open My images

Four winter scenes are saved in My Images. These are AI-generated photographic illustrations, not personal photographs. The cabin was created through the UI in journey 2; three supporting images were generated through the same application service with owner-authorized paid calls. Prompts and actual model records are included in source/supporting-generation-prompts.json.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Open My images](screenshots/current-072-library.jpg)

## 2. Create a named image list

Click New in Image lists and name the list Journey Demo - Holiday Card. The list keeps references to your saved images and their order.



## 3. Add selected images

Select a holiday image on the left, then click Add selected images. Repeat for the other three. The earlier documented example showed Holiday Lantern added as the first image.



## 4. Review the four-image sequence

All four images now appear on the right: Lantern, Village, Pines, Cabin. The numbered list determines collage cell order.



## 5. Change the order

Select Cabin in the right-hand list and click Move up once. The final sequence is Lantern, Village, Cabin, Pines. Click Create collage.



## 6. Understand the collage editor

The initial preview shows numbered placeholders. Choose print dimensions, layout, image fit and white spacing before rendering. These local layout operations do not make paid AI calls.



## 7. Choose a greeting card print target

Open Print target and select Greeting card A7 front. Photo/frame sizes and other print targets also appear in this menu.



## 8. Review A7 dimensions and layout

A7 front sets 7 by 5 inches, 2100 by 1500 pixels at 300 DPI. This example uses the four-image 2 by 2 grid, Fill cells (crop), and 0.1 inch white spacing. It creates front artwork, not a folded-card interior or envelope.



## 9. Confirm permission and preview

Confirm you have permission to combine the images, then click Preview collage. Inspect all four cells for cropping and order. The bright aurora cabin appears third after the reorder. No greeting-text editor is present in this version; add typography later in your print-design tool if desired.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Confirm permission and preview](screenshots/current-072-collage.jpg)

## 10. Choose where to export

Click Export PNG + JPEG, then select a parent folder. The app creates a new dated IconEvolver folder inside it. Here the parent is the project output folder.



## 11. Confirm successful export

The status reports collage.png, collage.jpg and provenance saved. Open export folder becomes available. The saved image is 2100 by 1500 pixels with 300 DPI metadata.



## 12. Keep print files and provenance together

Open export folder shows both images, PRINT_README.txt, provenance.json and SHA256SUMS.json. The provenance records dimensions, ordered sources, layout and generation origins. Check your printer bleed and safe-area requirements before ordering a card.



## Sources and capture notes

Generated source prompts and actual model records: source/supporting-generation-prompts.json.
Implementation: src/iconevolver/clients/windows/collage_window.py and src/iconevolver/services/collage.py.
Four generated scenes: Holiday Lantern, Winter Village, Winter Cabin and Snowy Pines.
The documentation ZIP includes the real print export as examples/holiday-card.
