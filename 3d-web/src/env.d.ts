// Replaces vite/client's types. build.sh defines import.meta.env.BASE_URL at build time.
interface ImportMeta {
  readonly env: { readonly BASE_URL: string };
}

/** esbuild's file loader: the import is the URL of the copied file. */
declare module '*.wasm' {
  const url: string;
  export default url;
}
