// Flavour for the AI opponents (difficulty levels come from the engine's LEVELS list): avatar initials, the figure
// whose portrait the commander panel shows, their sound and their lines.
export const PERSONAS = {
  1: {
    avatar: 'R2', figure: 'r2d2', sound: 'beep',
    start: ['Bwee-doo! *excited whistling*', 'Bip-bip-bwoooo? (Translation: “Be gentle.”)'],
    capture: ['*triumphant warble*', 'Dwee-bop! *spins dome*'],
    lost: ['*sad descending whistle*', 'Bwoo… *electronic raspberry*'],
    check: ['BWEEP! BWEEP!', '*frantic beeping*'],
    win: ['*victory trills* (it seems surprised too)'],
    lose: ['*low disappointed hum*'],
  },
  2: {
    avatar: '3P', figure: 'c3po', sound: 'beep',
    start: ['I am fluent in over six million forms of strategy. Chess is merely one of them.', 'Oh dear. I do hope you know the rules.'],
    capture: ['I believe that was within the regulations.', 'Terribly sorry about your piece.'],
    lost: ['Oh my! That was most irregular!', 'We’re doomed. Well — that piece is, anyway.'],
    check: ['Your king appears to be in some peril. Just an observation!'],
    win: ['Thank the Maker! A victory for logic.'],
    lose: ['I’m afraid I calculated the odds incorrectly. Again.'],
  },
  3: {
    avatar: 'SM', figure: 'han', sound: 'blip',
    start: ['Here’s where the fun begins.', 'Never tell me the odds. Just make your move.'],
    capture: ['Great shot, kid. Wait — that was me.', 'Didn’t even need a blaster.'],
    lost: ['Hey, I was using that!', 'Lucky shot. That’s all.'],
    check: ['Laugh it up, fuzzball. Your king’s exposed.'],
    win: ['Told you — fastest hands in the outer rim.'],
    lose: ['I’ve got a bad feeling about this rematch.'],
  },
  4: {
    avatar: 'WK', figure: 'chewbacca', sound: 'growl',
    start: ['RRRAAAARGH! (Translation: good luck. You’ll need it.)', '*stretches* Hrrrwwaagh.'],
    capture: ['*delighted roar*', 'WRRAAAHH!'],
    lost: ['*ominous growling* … careful now.', '*pounds the table*'],
    check: ['*bares teeth* RRRAAARGH!'],
    win: ['*happy rumbling* Victory hugs for everyone.'],
    lose: ['*eyes the nearest arm* … well played.'],
  },
  5: {
    avatar: 'JM', figure: 'yoda', sound: 'blip',
    start: ['Patience. The board will reveal its secrets.', 'Clear your mind. Then, move.'],
    capture: ['Attachment to pieces leads to suffering.', 'Balance has been restored.'],
    lost: ['A sacrifice, not a loss.', 'Interesting. You have been trained well.'],
    check: ['Your king, protect him you must.'],
    win: ['The student has much yet to learn.'],
    lose: ['Now you are the master.'],
  },
  6: {
    avatar: 'SL', figure: 'vader', sound: 'growl',
    start: ['Your feeble skills are no match for the power of the dark side.', 'I find your lack of tactics disturbing.'],
    capture: ['Everything is proceeding as I have foreseen.', 'Your piece has been… eliminated.'],
    lost: ['You underestimate my power.', 'An acceptable loss.'],
    check: ['Now witness the power of this fully operational attack.'],
    win: ['The circle is now complete.'],
    lose: ['Impossible… perhaps I have been too lenient.'],
  },
};

export function quip(level, event) {
  const p = PERSONAS[level] || PERSONAS[3];
  const list = p[event];
  if (!list?.length) return null;
  return list[Math.floor(Math.random() * list.length)];
}
