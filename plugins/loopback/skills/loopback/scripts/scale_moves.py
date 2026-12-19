"""Move bank for the Elad Gil scale section: what to do next, by rung, in plain words.

Each rung lists the moves that take a person from that rung to the next one up. The report shows moves from the
person's rung and the rung above, ordered by their weakest signals. Every move is said the way a friend would say
it: a plain action, one line on what it frees, and a done-test in plain words. No flags, file names, thresholds or
jargon in any visible text (guard G16 checks this at build time). The cutoffs behind the rungs are in scale.py.

Fields: signal (the scale signal it lifts, or None), title (the action), frees (what it gives back), done (how
they'll know it worked), skip (optional {signal: step}: other signals that show the person already does this), habit (optional: the
Loopback habit the move asks for; the move is dropped when the person or their system already does it most of the time),
needs (the move is shown only when its signal was measured: never recommend what could not be checked), when
(optional {signal: step}: shown only once that signal reaches the step), done_if (optional name of a personal fact in
scale_personal that shows it is already done, e.g. 'team'). No early-access move: local logs cannot show pre-release
use (early ids are codenames, dates are by day), so it could never be checked, detail ('steered': add the person's own most
hand-steered kind of work, from their scores).
A move is never shown when its own signal already reaches the step the move aims at, or when a skip signal reaches
its step: the report must not ask anyone to start doing what their numbers show they already do. Every move is about
the person's own work: nothing that needs a team, a company or anyone else to act (tests check this).
"""

BANK = [
    # The 99% -> top 10%: from chatting to handing over a whole task.
    [
        dict(signal='agentic', title='Give one weekly task to an agent that finishes it on its own, instead of chatting back and forth.',
             frees='The hour a week you spend copying answers between a chat window and your own files.',
             done='That task gets done for a month without you pasting anything in.'),
        dict(signal='first_time', habit='T04', title='Paste your real files in, not a description of them.',
             frees='The rounds of "no, that is not what I meant" before you get something usable.',
             done='The first answer is usable more often than not.'),
        dict(signal='habits', habit='T06', title='Tell it what done looks like before it starts.',
             frees='The time you spend checking a result and asking again.',
             done='You can say yes or no to what comes back in one look.'),
        dict(signal='attention', title='Use an agent app that can open your files for real work, and keep the chat app for quick questions.',
             frees='All the copy and paste in between.',
             done='Most of your AI time is spent in the agent app, not the chat.'),
    ],
    # Top 10% -> top 1%: from one helper to a small system that starts and checks work.
    [
        dict(signal='agent_started', title='Let a schedule start your routine sessions instead of you.',
             frees='The first half hour of your morning, every morning.',
             done='A routine runs all week and you only read what it found.'),
        dict(signal='habits', title='Save the instructions you keep retyping as a saved skill or rule the agent always reads.',
             frees='Explaining the same thing at the start of every session.',
             done='You stop typing the same paragraph twice.'),
        dict(signal='swarm', skip={'agent_started': 3}, title='Hand the long, separate part of a task to a second agent while you keep going.',
             frees='The time you spend waiting for one agent to finish before starting the next thing.',
             done='Two pieces of work finish in the time one used to take.'),
        dict(signal='first_time', habit='T23', title='Ask a second agent to check the work before you call it done.',
             frees='The mistakes you would otherwise find yourself next week.',
             done='Fewer things come back to you after you thought they were finished.'),
    ],
    # Top 1% -> top 0.5%: from running agents to running a team of them.
    [
        dict(signal='swarm', skip={'agent_started': 3}, title='Run your sessions from one orchestrator session instead of jumping between chats. Outsourcerer is one way to do it.',
             frees='The tab juggling, and the context you lose every time you switch.',
             done='On a busy day you check one place, not ten windows.'),
        dict(signal='attention', habit='T05', title='Write down when to stop and what not to touch before a long job starts, then leave it alone until it reports back.',
             frees='The afternoons you spend watching runs. That time goes to clients and strategy.',
             done='A long job finishes while you are doing something else.'),
        dict(signal='first_time', habit='T23', title='Make a second checker the last step of every change.',
             frees='Reopening work you thought was finished.',
             done='Finished means finished: nothing you shipped last week needs another pass.'),
        dict(signal='growth', detail='steered', title='Take the job you steer most by hand and turn it into one your agents run start to finish.',
             frees='The hours of steering that job eats every week.',
             done='That job gets done without you in the loop, and you only see the result.'),
    ],
    # Top 0.5% -> top 0.1%: from a team to a department that checks itself.
    [
        dict(signal='swarm', done_if='team', title='Run your biggest job as a team of about ten agents with one lead, each with its own piece and its own files.',
             frees='Weeks of calendar on big projects: they start finishing in days.',
             done='A project you would have planned for a week is done in a day or two.'),
        dict(signal='first_time', habit='T23', title='Have agents check each other, so you only look at what they disagree on.',
             frees='Reviewing everything yourself.',
             done='You review a short list of disagreements, not every change.'),
        dict(signal='attention', habit='T05', title='Write down when to stop and what not to touch before a long job starts, then leave it alone until it reports back.',
             frees='The hours you still spend watching. They go to the calls only you can make.',
             done='Most days you read results instead of watching work happen.'),
        dict(signal='growth', detail='steered', title='Take the job you steer most by hand and turn it into one your agents run start to finish, with its check built in.',
             frees='Your steering hours, for strategy.',
             done='That job runs without you and its result arrives already checked.'),
    ],
    # Top 0.1%: keep the lead. Personal moves only: what one person changes in their own week.
    [
        dict(signal='habits', habit='T26', title='Keep a small set of real past tasks with known good answers, and rerun them whenever you change your setup.',
             frees='Finding out weeks later that a change quietly broke something.',
             done='A change that makes things worse shows up the same day.'),
        dict(signal='attention', title='Read results at two set times a day instead of checking in whenever a run finishes.',
             frees='The small interruptions that break up your focus all day, so each hour of yours buys more agent work.',
             done='Your agents work at least twice as many hours for each hour you give them.'),
        dict(signal='habits', habit='T06', title='Put the test for done into every brief before work starts, so your agents can show they finished.',
             frees='Opening each result to decide if it is really done.',
             done='Most results arrive with their own proof that they are done.'),
        dict(signal='growth', detail='steered', title='Take the job you steer most by hand and turn it into one your agents run start to finish, with its check built in.',
             frees='Your steering hours, for strategy.',
             done='That job runs without you and its result arrives already checked.'),
        dict(signal='model_lag', needs=True, title='Try each new model the week it ships, on a few real tasks you have done before, and switch when it wins.',
             frees='Living a model behind without knowing it.',
             done='You know within a week whether a new model is better for your work.'),
    ],
]

# One plain line per rung: what the next step up gives the person back.
FREES = [
    'Climbing one step hands the repetitive part of your week to an agent, so your hours go to the work only you can do.',
    'The next step takes the routine starts off your plate, so your mornings go to decisions instead of setup.',
    'The next step moves you from watching runs to reading results, which frees whole afternoons for clients and strategy.',
    'The next step turns week-long projects into days and leaves your attention for the calls only you can make.',
    'From here the gains come from checking well and spending less of your attention on each result, so your time goes to direction, not supervision.',
]
