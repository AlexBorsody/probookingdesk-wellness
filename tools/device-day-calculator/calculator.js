const form = document.querySelector('#equipment-form');
const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2, minimumFractionDigits: 0 });
const sessions = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

function setResult(id, text) {
  document.getElementById(id).textContent = text;
}

function breakEven(cost, margin) {
  if (cost === 0 && margin >= 0) return '0 completed sessions';
  if (margin <= 0) return 'No break-even';
  const count = Math.ceil(cost / margin);
  return sessions.format(count) + (count === 1 ? ' completed session' : ' completed sessions');
}

function calculate() {
  if (!form.reportValidity()) return;
  const input = name => form.elements[name].valueAsNumber;
  const daily = Math.round(input('daily') * 100);
  const lease = Math.round(input('lease') * 100);
  const margin = Math.round(input('margin') * 100);
  const days = input('days');
  const booked = input('bookings');
  const capacity = days * input('slots');
  const completed = booked * input('attendance') / 100;
  const contribution = Math.round(completed * margin);
  const rental = days * daily;
  const rentalNet = contribution - rental;
  const leaseNet = contribution - lease;
  let summary = 'Both options cost the same at this schedule.';
  if (rental < lease) summary = 'Daily rental costs ' + dollars.format((lease - rental) / 100) + ' less this month.';
  if (lease < rental) summary = 'The lease costs ' + dollars.format((rental - lease) / 100) + ' less this month.';
  if (rentalNet < 0 && leaseNet < 0) summary += ' Both options fall short of covering equipment.';
  if (booked > capacity) {
    const minimumDays = Math.ceil(booked / input('slots'));
    const nextStep = minimumDays > 31 ? 'Reduce bookings per month or make more sessions available per day.' :
      'Plan at least ' + minimumDays + ' rental days or revise the session count.';
    summary = 'The rental schedule has ' + sessions.format(capacity) + ' slots for ' + sessions.format(booked) +
      ' bookings. ' + nextStep;
  }
  setResult('rental-net', booked > capacity ? 'Over capacity' : dollars.format(rentalNet / 100));
  setResult('lease-net', dollars.format(leaseNet / 100));
  setResult('completed', sessions.format(completed));
  setResult('rental-bill', dollars.format(rental / 100));
  setResult('lease-bill', dollars.format(lease / 100));
  setResult('daily-break-even', breakEven(daily, margin));
  setResult('lease-break-even', breakEven(lease, margin));
  setResult('result-summary', summary);
}

form.addEventListener('submit', event => {
  event.preventDefault();
  calculate();
});
form.addEventListener('reset', () => setTimeout(calculate, 0));
form.querySelector('button[type="submit"]').disabled = false;
calculate();
