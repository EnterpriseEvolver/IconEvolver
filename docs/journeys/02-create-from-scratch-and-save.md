# Create an original image and save it to My Images

Open Create from scratch, provide a text prompt, generate an image with the selected provider, review it and save a named copy locally. Only text is sent; there is no third-party source photograph or corroborated source license.

## Journey sequence

1. Open Create from scratch
2. Write the original image prompt
3. Review the generated output
4. Save to My Images and name the image
5. Check the save confirmation
6. Reopen My Images

Starting with an app idea? Use Trademark Advisor > Build naming shortlist, then describe a visual motif in your prompt. Keep your proposed name private if you wish. Guide 01 covers finding existing artwork and saving brand assets.
Updated 21 December 2026. Screens showing IconEvolver 0.7.2 and actual third-party pages illustrate the workflow. Detailed steps without current captures are provided as text.
The earlier authorized winter cabin generation used gemini-nano-banana-3 as both its requested and reported model.
My Images is local storage. The Type label Community artwork means eligible provenance for the Community export workflow; it does not mean the image has already been uploaded or published.

## 1. Open Create from scratch

From the main window choose Create from scratch. Choose Google or OpenAI and a supported image model. Reuse a securely stored key or use Set up key; never include the key in the prompt. Opening the editor and preparing your prompt does not send a paid request.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Open Create from scratch](screenshots/current-072-create.jpg)

## 2. Write the original image prompt

Original square winter holiday illustration: a cozy red cabin, snowy pine trees, warm glowing windows and northern lights. Beautiful photographic realism, no people, no text, no logos. Review the text, then click Generate with Google (paid).

## 3. Review the generated output

The left pane identifies text-only input, and the right pane displays your result. Review the artwork, provider terms and potential third-party rights before using it.

## 4. Save to My Images and name the image

Click Save to My Images. Replace the suggested name with Journey Demo - Winter Cabin, then click OK. Naming the saved image does not publish it.

## 5. Check the save confirmation

The status confirms Saved to My Images. You can now close the generation window without losing this named copy. Saving does not run another generation.

## 6. Reopen My Images

Click My images on the main window. The new winter image is listed with its save time. Edit opens the saved artwork; Copy to Community starts a separate, explicit public-export workflow.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Reopen My Images](screenshots/current-072-library.jpg)

## Sources and capture notes

Current implementation: src/iconevolver/clients/windows and src/iconevolver/services. Supporting source documents are in source/.
UI: src/iconevolver/clients/windows/edit_window.py and image_library.py
Core: src/iconevolver/services/editing.py and image_library.py
The winter cabin was generated in the GUI. Three supporting winter images for the holiday-card guide were generated through the same application service, then saved into My Images; their exact prompts are in source/supporting-generation-prompts.json.
