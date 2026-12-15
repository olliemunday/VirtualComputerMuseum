// Replaces vite/client's types. build.sh defines import.meta.env at build time.
interface ImportMeta {
  /** WEB_RELEASE: the public website build (deploy/build-site.py): desktop-app-only features (the Custom PC Builder) are left out. */
  readonly env: { readonly BASE_URL: string; readonly WEB_RELEASE: boolean };
}

/** esbuild's file loader: the import is the URL of the copied file. */
declare module '*.wasm' {
  const url: string;
  export default url;
}
declare module '*.hdr' {
  const url: string;
  export default url;
}
