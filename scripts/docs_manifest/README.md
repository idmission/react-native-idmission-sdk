# React Native wrapper documentation and docs-manifest.json

The React Native wrapper docs are two hand-edited, self-contained pages in this repository:

| Page | Served at |
|---|---|
| `Android-React-Wrapper-2.html` | https://documentation.idmission.com/identity/Android-React-Wrapper-2/Android-React-Wrapper-2.html |
| `iOS-React-Wrapper-2.html` | https://documentation.idmission.com/identity/iOS-React-Wrapper-2/iOS-React-Wrapper-2.html |

The docs site ([idmission-docs](https://github.com/Idmission-LLC/idmission-docs), docs.idmission.com)
imports them from `s3://documentation.idmission.com/identity/<folder>/` and uses each folder's
`docs-manifest.json` to see that the page changed and that an upload is complete. These folders have no
`index.html`: the manifest's `entry` names the page.

## When you update a page

1. Edit the page as before, and commit.
2. Run `scripts/docs-package.sh`. For each page it writes `build/docs/<folder>/`:
   - a copy of the page with `Version <version> · Updated <date>` under its subtitle. The version is the
     wrapper version in `package.json`; the date is the last commit that changed that page (today, if it has
     uncommitted changes), so rebuilding an unchanged page gives the same result.
   - `docs-manifest.json`: folder, entry page, platform (`react-native`), `sdkVersion`, `commit`, the
     `sha256` of the page and one `contentHash`.
3. Upload each **`build/docs/<folder>/`** (not the page in the repository) as `identity/<folder>/`.
   Copy the manifest last if you can, e.g.:

   ```sh
   aws s3 cp build/docs/Android-React-Wrapper-2/Android-React-Wrapper-2.html s3://documentation.idmission.com/identity/Android-React-Wrapper-2/
   aws s3 cp build/docs/Android-React-Wrapper-2/docs-manifest.json s3://documentation.idmission.com/identity/Android-React-Wrapper-2/
   ```

   Copying it earlier is safe: the import waits until the page matches its hash.

`contentHash` changes when the page changes, or when the wrapper version changes (it is shown on the
page). The docs site skips the folder when `contentHash` is the same as its last import.

### Run it automatically after each commit

`scripts/git-hooks/post-commit` runs `scripts/docs-package.sh` after any commit that changes either page
or the version in `package.json`, and does nothing for other commits. Turn it on once per clone:

```sh
git config core.hooksPath scripts/git-hooks
```

Skip it for one commit with `SKIP_DOCS_PACKAGE=1 git commit ...`. If it fails, the commit is kept; run
`scripts/docs-package.sh` by hand.

## The scripts

- `make_docs_manifest.py` writes the manifest for any docs folder. It is the same script as in the
  Android and iOS SDK repositories (`scripts/docs_manifest/`), plus `--entry` for folders without an
  `index.html`; keep the copies the same.
- `package_wrapper_docs.py` builds one page's upload folder; `scripts/docs-package.sh` gives it the
  version and date.

Both need only Python 3. Tests: `python3 -I -m unittest discover -s scripts/docs_manifest`
