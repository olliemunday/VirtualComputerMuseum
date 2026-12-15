// The ENIAC's guided tour (src/tour.ts): ten stops round the U, each a view worked out from the model's cell nodes
// (models/computers/eniac/model/NOTES.md) and a short text. Facts are kept to what is well established; where the
// model's front is the modeller's best guess (NOTES.md "Front evidence" and "Assumptions"), the text says so.
//
// Seen from the open end of the U (the home view): the left run holds Accumulators 9-3, the divider, Accumulators
// 2-1, Function Table 1, the master programmer, the cycling unit and the initiating unit (nearest); the back holds
// Accumulators 14-11, the multiplier and Accumulator 10; the right run Accumulators 15-16, Function Table 2,
// Accumulators 17-18, Function Table 3, Accumulators 19-20, the constant transmitter and the printer (nearest).
import type { TourSpec } from './tour';

export const ENIAC_TOUR: TourSpec = {
  title: 'Guided tour',
  stops: [
    {
      id: 'overview', title: 'ENIAC, 1946', view: 'home',
      body: [
        'ENIAC, the Electronic Numerical Integrator and Computer, was built at the Moore School of Electrical Engineering, University of Pennsylvania. It was finished in 1945 and shown to the public in February 1946.',
        'It had about 17,468 vacuum tubes and weighed about 30 short tons. Its 40 panels stood in a U around the room, as in this model of the 1946 Moore School layout.',
        'It worked in decimal, not binary. A program was set up by hand, with plug-in cables between the panels and switches on their fronts. The corner troughs and the tray shelf above the panels follow the drawings and the 1946 report. The hanging and floor cables are only illustrative: the real wiring changed with every problem.',
      ],
    },
    {
      id: 'start', title: 'Initiating and cycling units',
      view: { nodes: ['ENIAC_Initiating', 'ENIAC_Cycling'], height: 1.45, out: 3.0, along: 1.6, up: 0.35 },
      body: [
        'The initiating unit, nearest the open end, is where an operator cleared the machine and started a computation.',
        'Beside it, the cycling unit is the clock. It sends out a steady train of pulses at 100 kHz, which keeps every other panel in step.',
      ],
    },
    {
      id: 'master-programmer', title: 'Master programmer',
      view: { nodes: ['ENIAC_MP_P1', 'ENIAC_MP_P2'], height: 1.6, out: 2.7, along: 1.2, up: 0.3 },
      body: [
        'These two panels steer the program. They count how many times a sequence of steps has run and choose which sequence runs next.',
        'That is how ENIAC could repeat a calculation in a loop, or move on once it had run enough times.',
      ],
    },
    {
      id: 'function-tables', title: 'Function tables',
      view: { nodes: ['ENIAC_FT1_P1', 'ENIAC_FT1_P2'], height: 1.3, out: 2.6, along: -1.0, up: 0.25 },
      body: [
        'These two panels are Function Table 1. Function Tables 2 and 3 stand across the room, between the accumulators.',
        'Each pair of panels worked with a portable function table on wheels: a large bank of switches that held a table of numbers the program could look up. The portable tables are not in this model.',
      ],
    },
    {
      id: 'accumulators', title: 'Accumulators',
      view: { nodes: ['ENIAC_Acc_05'], height: 1.5, out: 2.6, along: 3.4, up: 0.5 },
      body: [
        'Twenty of the 40 panels are accumulators. Each one holds a ten-digit decimal number with its sign, and can add to it or subtract from it.',
        'Together they were the machine\'s memory and its adder. Working in step, ENIAC could do about 5,000 additions a second.',
      ],
    },
    {
      id: 'multiplier', title: 'Multiplier',
      view: { nodes: ['ENIAC_Mult_P2'], height: 1.4, out: 4.3, along: 0.4, up: 0.35 },
      body: [
        'The three panels on the back row, next to Accumulator 10, are the high-speed multiplier. It works with several accumulators, which hold the numbers and collect the result.',
        'The panel fronts follow the original drawings and photos, but knob and socket counts are repeated where the photos cannot be read.',
      ],
    },
    {
      id: 'divider', title: 'Divider and square rooter',
      view: { nodes: ['ENIAC_DivSqrt'], height: 1.45, out: 1.9, along: 0.7, up: 0.15 },
      body: [
        'This single panel divides and takes square roots, working with several accumulators.',
        'Its front here is a best guess. No drawing or clear photo of it was found, so it was built from parts like an accumulator\'s.',
      ],
    },
    {
      id: 'constant-transmitter', title: 'Constant transmitter',
      view: { nodes: ['ENIAC_CT_P2'], height: 1.4, out: 3.0, along: -1.0, up: 0.3 },
      body: [
        'The constant transmitter feeds numbers into the machine: numbers read from punched cards by an IBM card reader, and fixed numbers set on its switches. The card reader is not modelled.',
        'These three fronts are fitted to the panel size from the drawings and are partly interpretive. The third panel was drawn shallower than shown here.',
      ],
    },
    {
      id: 'printer', title: 'Printer',
      view: { nodes: ['ENIAC_Prt_P2'], height: 1.4, out: 3.0, along: -1.0, up: 0.3 },
      body: [
        'Despite its name, the printer did not print. It collected results from the accumulators and sent them to an IBM card punch, which punched them onto cards. The punch is not modelled.',
        'As with the constant transmitter, these fronts are partly interpretive, and the first and third panels were drawn shallower than shown here.',
      ],
    },
    {
      id: 'rear', title: 'The back of the panels',
      view: { nodes: ['ENIAC_Acc_05'], height: 1.4, depth: 0.61, out: -2.6, along: 3.4, up: 0.9 },
      body: [
        'Behind each panel is a deep cabinet full of tubes, closed by hinged doors. Thousands of tubes made a lot of heat, so air was drawn in through the louvres and filters in the doors.',
        'No photo shows the back with these covers on, so this side is modelled from the original drawings.',
      ],
    },
  ],
};
