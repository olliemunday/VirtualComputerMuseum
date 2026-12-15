import { newQuickJSWASMModuleFromVariant, newVariant, shouldInterruptAfterDeadline } from 'quickjs-emscripten-core';
import base from '@jitl/quickjs-wasmfile-release-sync';
export async function loadQuickJS(wasmBinary) { return newQuickJSWASMModuleFromVariant(newVariant(base, { wasmBinary })); }
export { shouldInterruptAfterDeadline };
