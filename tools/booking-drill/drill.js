const calendar = document.querySelector('#calendar');
const log = document.querySelector('#log');
const outcome = document.querySelector('#outcome');
const next = document.querySelector('#next');
const compare = document.querySelector('#compare');
const buttons = [...document.querySelectorAll('[data-drill]')];

const drills = {
  waitlist: {
    title: 'Waitlist refill',
    setup: 'Tuesday is open. A patient booked on Friday can come earlier.',
    guard: 'Compare what happens when the vacated slot is left alone.',
    initial: { tuesday: 'Open', friday: 'Morgan · booked' },
    slots: { tuesday: 'Tuesday · 2 p.m.', friday: 'Friday · 2 p.m.' },
    steps: [
      state => {
        state.tuesday = 'Morgan · held';
        return 'Tuesday is offered to Morgan. The Friday booking stays in place until Morgan accepts.';
      },
      state => {
        state.tuesday = 'Morgan · booked';
        state.friday = 'Open';
        return 'Morgan accepts Tuesday. The calendar releases Friday. The move alone adds zero appointments.';
      },
      (state, safeguarded) => {
        if (!safeguarded) return 'Friday stays open. The workflow ended when Morgan accepted.';
        state.friday = 'Casey · booked';
        return 'Casey accepts Friday. Both bookings are in place, with attendance still to verify.';
      },
      state => {
        state.tuesday = 'Morgan · attended';
        if (state.friday.startsWith('Casey')) state.friday = 'Casey · attended';
        return 'The attendance ledger closes. The example assumes Morgan would have attended Friday without a move.';
      }
    ],
    result(state) {
      const gained = [state.tuesday, state.friday].filter(value => value.endsWith('attended')).length - 1;
      return gained ? ['passed', 'Pass · One net kept appointment. Both patients attended.'] :
        ['missed', 'Gap · Zero net kept appointments. Tuesday filled and Friday went unused.'];
    }
  },
  equipment: {
    title: 'One laser, two bookings',
    setup: 'Two rooms and two providers share one laser. The first treatment occupies it from 10 to 10:40, including turnover.',
    guard: 'Compare what happens when the calendar checks the provider and room only.',
    initial: { first: 'Open', second: 'Open', consult: 'Open' },
    slots: { first: 'Room A · 10 a.m.', second: 'Room B · 10:15 a.m.', consult: 'Room B · 10:30 a.m.' },
    steps: [
      state => {
        state.first = 'Laser treatment · booked';
        state.laserReservation = { start: 600, end: 640 };
        return 'The Room A booking reserves the laser until 10:40.';
      },
      (state, safeguarded) => {
        const request = { start: 615, end: 655 };
        const { start, end } = state.laserReservation;
        const overlaps = start < request.end && request.start < end;
        if (safeguarded && overlaps) {
          state.second = 'Laser request · blocked';
          return 'Room B is free at 10:15. The required laser is still reserved, so the request is blocked.';
        }
        state.second = 'Laser treatment · booked';
        return 'Room B looks free, so a second laser treatment is booked during the first.';
      },
      state => {
        const roomFree = !state.second.endsWith('booked');
        state.consult = roomFree ? 'Consultation · booked' : 'Consultation · blocked';
        return roomFree ? 'The 10:30 consultation uses Room B and doesn’t need the laser. It goes ahead.' :
          'The overlapping laser appointment also takes Room B out of use for the consultation.';
      }
    ],
    result: state => state.second.endsWith('blocked') && state.consult.endsWith('booked') ?
      ['passed','Pass · One laser booking. The unrelated consultation still fits.'] :
      ['missed','Gap · Two bookings need the same laser at once, and the consultation lost its room.']
  },
  duplicate: {
    title: 'Same event, sent twice',
    setup: 'The booking system reports one consultation, then delivers the same event again.',
    guard: 'Compare processing each delivery without checking its event ID.',
    initial: { visit: 'Open', messages: '0 confirmations' },
    slots: { visit: 'Tuesday · 11 a.m.', messages: 'Confirmation queue' },
    steps: [
      (state, safeguarded) => processConfirmation(state, 'BOOK-27', safeguarded),
      (state, safeguarded) => processConfirmation(state, 'BOOK-27', safeguarded)
    ],
    result: state => state.count === 1 ?
      ['passed','Pass · One booking and one confirmation queued.'] :
      ['missed','Gap · One booking, two confirmations queued.']
  },
  optout: {
    title: 'Waitlist opt-out',
    setup: 'The desk prepares an offer for a patient who was on the waitlist.',
    guard: 'Compare using the old waitlist snapshot without checking permission again.',
    initial: { visit: 'Open', contact: 'Opted in' },
    slots: { visit: 'Wednesday · 3 p.m.', contact: 'Waitlist status' },
    steps: [
      state => {
        state.visit = 'Offer prepared';
        return 'An offer is prepared. It has not entered the message queue.';
      },
      state => {
        state.contact = 'Opted out';
        return 'The patient leaves the waitlist while the offer is being prepared.';
      },
      (state, safeguarded) => {
        if (safeguarded && state.contact === 'Opted out') {
          state.visit = 'Open · offer suppressed';
          return 'The workflow rechecks the current waitlist status and suppresses the offer.';
        }
        state.visit = 'Offer queued';
        return 'The workflow uses the old snapshot and queues the offer anyway.';
      }
    ],
    result: state => state.visit.endsWith('suppressed') ?
      ['passed','Pass · No offer queued. The opening is available for another eligible patient.'] :
      ['missed','Gap · A message was queued after the patient opted out.']
  }
};

function processConfirmation(state, eventId, safeguarded) {
  if (safeguarded && state.seen.has(eventId)) return eventId + ' arrived again. The workflow already processed it.';
  state.seen.add(eventId);
  state.visit = 'Consultation · booked';
  state.count += 1;
  state.messages = state.count + (state.count === 1 ? ' confirmation' : ' confirmations');
  return eventId + ' received. One confirmation added to the queue.';
}

const params = new URLSearchParams(location.search);
const campaignKeys = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'];
// The drill is an intermediate first-party step, so keep approved campaign labels on its pilot link.
document.querySelectorAll('a[href="/book/"]').forEach(anchor => {
  const url = new URL(anchor.href);
  for (const key of campaignKeys) {
    const value = params.get(key);
    if (value) url.searchParams.set(key, value.slice(0, 150));
  }
  anchor.href = url.href;
});

const requested = params.get('drill');
let selected = Object.hasOwn(drills, requested) ? requested : 'waitlist';
let state;
let step;
let safeguards;

function renderCalendar() {
  calendar.replaceChildren();
  for (const [key, label] of Object.entries(drills[selected].slots)) {
    const item = document.createElement('li');
    const caption = document.createElement('span');
    const value = document.createElement('strong');
    caption.textContent = label;
    value.textContent = state[key];
    item.append(caption, value);
    calendar.append(item);
  }
}

function start() {
  const drill = drills[selected];
  state = { ...drill.initial, seen: new Set(), count: 0 };
  step = 0;
  safeguards = !compare.checked;
  document.querySelector('#drill-title').textContent = drill.title;
  document.querySelector('#setup').textContent = drill.setup;
  document.querySelector('#guard-note').textContent = drill.guard;
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.drill === selected));
  log.replaceChildren();
  outcome.textContent = 'Ready to run.';
  delete outcome.dataset.result;
  next.disabled = false;
  renderCalendar();
}

for (const button of buttons) {
  button.addEventListener('click', () => {
    selected = button.dataset.drill;
    compare.checked = false;
    start();
  });
}
compare.addEventListener('change', start);
document.querySelector('#reset').addEventListener('click', start);
next.addEventListener('click', () => {
  const drill = drills[selected];
  const event = drill.steps[step](state, safeguards);
  step += 1;
  const line = document.createElement('li');
  line.textContent = event;
  log.append(line);
  renderCalendar();
  if (step === drill.steps.length) {
    const [status, summary] = drill.result(state);
    outcome.dataset.result = status;
    outcome.textContent = event + ' ' + summary;
    next.disabled = true;
  } else outcome.textContent = event;
});
start();
