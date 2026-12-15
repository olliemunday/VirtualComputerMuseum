// One Apple II disk (the DOS 3.3 System Master), on the stock 5.25" floppy model. It goes on the table at once as a plain
// library item (its own from then on: the 5.25" model with its label drawn), and the package object goes.
export function init(host) {
  host.media.spill(() => host.remove({ keep: true }));
}
