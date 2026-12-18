# Create an original image and save it to My Images

Open Create from scratch, provide a text prompt, generate an image with the selected provider, review it and save a named copy locally. Only text is sent; there is no third-party source photograph or corroborated source license.

## Journey sequence

1. Open Create from scratch
2. Write the original image prompt
3. Review the generated output
4. Save to My Images and name the image
5. Check the save confirmation
6. Reopen My Images

Paid generation was expressly authorized for this documentation. The actual requested and reported model in these captures is gemini-nano-banana-3.
My Images is local storage. The Type label Community artwork means eligible provenance for the Community export workflow; it does not mean the image has already been uploaded or published.

## 1. Open Create from scratch

From the main window choose Create from scratch. Choose Google or OpenAI and a supported image model. Reuse a securely stored key or use Set up key; never include the key in the prompt.

![Open Create from scratch](screenshots/20-create-start.jpg)

## 2. Write the original image prompt

Original square winter holiday illustration: a cozy red cabin, snowy pine trees, warm glowing windows and northern lights. Beautiful photographic realism, no people, no text, no logos. Review the text, then click Generate with Google (paid).

![Write the original image prompt](screenshots/21-create-prompt.jpg)

## 3. Review the generated output

The left pane explains that input is text only; the right pane shows the actual winter cabin result. Review provider terms and possible third-party rights. Generation itself does not establish exclusivity.

![Review the generated output](screenshots/22-create-result.jpg)

## 4. Save to My Images and name the image

Click Save to My Images. Replace the suggested name with Journey Demo - Winter Cabin, then click OK. Naming the saved image does not publish it.

![Save to My Images and name the image](screenshots/23-create-save-name.jpg)

## 5. Check the save confirmation

The status confirms Saved to My Images. You can now close the generation window without losing this named copy. Saving does not run another generation.

![Check the save confirmation](screenshots/24-create-saved.jpg)

## 6. Reopen My Images

Click My images on the main window. The new winter image is listed with its save time. Edit opens the saved artwork; Copy to Community starts a separate, explicit public-export workflow.

![Reopen My Images](screenshots/25-my-images-saved.jpg)

## Sources and capture notes

Captured in the real IconPress 0.6.0 Windows preview on 2026-12-18. Screenshots are actual application or browser states, not mockups.
Current implementation: src/iconpress/clients/windows and src/iconpress/services. Supporting source documents are in source/.
UI: src/iconpress/clients/windows/edit_window.py and image_library.py
Core: src/iconpress/services/editing.py and image_library.py
The winter cabin was generated in the GUI. Three supporting winter images for the holiday-card guide were generated through the same application service, then saved into My Images; their exact prompts are in source/supporting-generation-prompts.json.
