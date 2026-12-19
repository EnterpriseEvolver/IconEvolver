# Store package preparation

AppxManifest.xml uses the actual identity assigned to IconEvolver in Partner
Center on December 18, 2026. The product is reserved and in draft, not published.
The manifest targets a Windows desktop process, x64, Windows 10 build 19041 or
later. The current manifest version is 0.7.1.0.

The unsigned candidate is `dist/store/IconEvolver-0.7.1-M6-x64.msix`, created by
`tools/build_msix.py`. Microsoft MakeAppx validation and package CRC/manifest
checks passed. Its report records installation_tested=false and
store_submitted=false. This is a candidate, not an approved or published release.

The build tool first verifies every frozen input against FILES.sha256.json, stages
the complete app and documentation, creates PNG packaging assets from the approved
ICO, checks the reserved identity/version and invokes MakeAppx with validation
enabled. Existing output/staging is never overwritten.

MakeAppx came from Microsoft's NuGet package Microsoft.Windows.SDK.BuildTools
10.0.28000.3231, downloaded to the ignored build directory. Package SHA-256:
`8a4264ae5b6294fbe74718f954fe276a5ee88c0df2b2483a6e5f53ce2be963d0`.
MakeAppx Authenticode status was Valid, signer Microsoft Corporation. No SDK
installer or test trust certificate was installed.

Before submission, test installation and updates, My Images and migrated data,
Windows Credential Manager, exports outside the package, local help PDFs and
Community browser links. The packaged process needs the declared runFullTrust
capability because it is a desktop Python/Tk application; explain this in Store
certification notes. Do not disable certificate validation or install a test root
certificate merely to bypass package trust.

Official instructions: [Generate MSIX package components](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-manual-conversion).
Store product: [IconEvolver](https://partner.microsoft.com/en-US/dashboard/products/9N9JPV8GT3P3/overview).
