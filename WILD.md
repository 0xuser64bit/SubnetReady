# Wild

**Where we are:** all seven phases are done. It has been seen running in a browser, on a phone-sized
screen, in a terminal and on a local chain, and the full check passed from fresh clones
([QA_REPORT.md](QA_REPORT.md)). Going on from here means a third pass: see **Next**.

Built on the branch `wild/counterfeiters`, and merged into `main` on 2027-01-02.

## The pitch

Your subnet prints money for anyone its scoring code believes. SubnetReady hires seven
counterfeiters who read that code and hand it fake work until something pays, in your
browser, your terminal or CI. Each one who gets paid signs a confession: the fake answer,
the line that paid for it, and a failing test.

## First judgment, before any change

Judged as the hackathon would, and then as a subnet owner would.

| What | Brutal version |
| --- | --- |
| Problem | Migration ends. Once a subnet is on v11 there is no reason to come back. |
| Reach | It checks that calls are real and signatures are real. It never asks whether the *work* is real, which is the one thing a subnet pays for. |
| Its own starter | `validator.py` scores answers outside any `try`. One odd answer that makes `score` raise ends the round for every miner. A `NaN` would enter the moving average and never leave. |
| Originality | Thirty-six lint rules, a table of findings. Correct, careful, and nobody would describe it to a friend. |
| The page | Cream paper, high-contrast serif, one italic word in terracotta, a capital-letter label over every heading. It is the page every generator makes. |
| The field | At least ten other entries *simulate* incentive attacks with made-up agents and made-up scores. None of the ones found in a search takes the subnet's own scoring file and tries to fool it. |

## Walls

**Written**

- "SubnetReady checks Bittensor v11 code against the real SDK." (`CONTRIBUTING.md`, Scope)
- "Never executes the target project." (`docs/architecture.md`, Security model)
- "It proves a call is well formed, not that it does what you want." (`README.md`, Limits)
- "Replace the example task. As written, any miner can solve it for free." (starter README:
  the tool knows about the hole and only mentions it)
- "Redesign: skipped, the design is consistent and legible." (`LAUNCH_READINESS.md`)

**Baked in**

- Five examples, three tabs, one mood, four severities.
- Every result is a row with a severity, a line number and a hint.
- The page's first sight is a list of errors.

**Unspoken**

- A checker reads. It never does the thing it warns about.
- The tool is on your side.
- A check finishes. Then it is silent until you ask again.
- The person using it is the defender.
- A developer tool has no people in it, and never mentions money.
- Proof that code is good looks like green text.

The last six are the ones worth breaking.

## Ideas

### First wave, binned

1. Simulate Sybils, weight copiers and cartels against a model of Yuma consensus. Ten entries do this.
2. A chat assistant that answers Bittensor questions.
3. A health dashboard for every subnet.
4. A VS Code extension.
5. Readiness badges and a leaderboard of subnets.
6. Let a language model fix what `fix` will not.
7. Dark mode.
8. Migration progress as levels and points.

### The rest

9. **The cemetery.** Each removed v10 name has a headstone with its real dates and the number of repositories still visiting.
10. **Obituaries.** `explain AsyncSubtensor` returns a newspaper obituary with surviving relatives (`bt.Subtensor`).
11. **The museum of things that never existed.** Every invented API name found in public code, catalogued as if it were a discovered species, with its range and its nearest living relative.
12. **The court.** Findings are charges, the recorded SDK is the only witness, and the author may object.
13. **Possession.** v10 code runs unmodified on v11 through a shim that complains about it the whole time.
14. **The understudy.** A pretend `bittensor` built from the recorded signatures, so a validator can rehearse without a chain.
15. **The reverse linter.** It writes v11 code that is subtly wrong and asks you to find it.
16. **The interpreter at the border.** Two offices, v10 and v11, and a clerk who refuses to translate what has no equivalent.
17. **The weight letter.** Every `set_weights` explained as a payslip addressed to the miner.
18. **The miner's complaint desk.** Miners who scored zero write to you, citing the line.
19. **A subnet in a matchbox.** The whole round, miner and validator and chain, in one printable strip of paper.
20. **The night shift.** The tool keeps working after the report, and comes back when it finds something.
21. **The safe-cracker's stethoscope.** Hear your scoring function: each branch has a pitch, so a leaky one sounds wrong.
22. **Judge the judge.** Validators are scored by miners on whether the scoring was fair.
23. **The last honest miner.** You play the only miner doing the work and watch what you are paid next to those who do not.
24. **Protocol archaeology.** Dig down through SDK releases and find the layer where your code would have been correct.
25. **Forged signatures as handwriting.** The fourteen probe requests drawn as fourteen attempts at one signature.
26. **Your code as currency.** The scoring function is engraved as a banknote, because that is what it is: the thing that decides what the money is worth.
27. **The counterfeiters.** People who read your scoring code and try to be paid by it without doing the work.
28. **The confession.** A finding is a signed statement by whoever exploited it, with the evidence attached.
29. **The empty chair.** You take a seat among the forgers and try to fool your own code by hand.
30. **The portrait on the money** belongs to whoever the subnet really pays.
31. **The ultraviolet lamp.** Turn it on, and what cannot be seen in ordinary light shows: the line that paid.
32. **The chain as the witness.** The forgers register as real miners on a real local chain, and its weights say who was paid.

### Pivots considered

- *Keep the engine, change the subject:* a linter for any SDK that changed under its users. Useful, dull.
- *Turn it inside out:* the tool attacks you, and the user becomes the one being tested. **Taken.**
- *Change who it is for:* a tool for miners, to find subnets that pay for nothing. The same engine with the wrong client. It would hurt live subnets, so no.
- *Keep the feeling, drop the rest:* only the museum (11), as a site with no tool. Lovely, and no reason to install it.

### Pushed three times

**27, the counterfeiters.** A fuzzer with names → they work on *your* file, each with one
trade, and every success is a test you can run → one of them never stops: he keeps
engraving in the back room while you read, and interrupts you minutes later with a plate
that pays.

**26, code as currency.** A drawing derived from the code → its face value is the share of
pay that buys real work, and each successful forgery is a hole punched through it → whoever
your subnet pays most has their portrait on your money, and it is only the honest miner's
if you earn that.

**11, the museum.** A list of invented names → a catalogue → the whole product is one
question asked three times. Is this *code* real? Is this *signature* real? Is this *work*
real? That is what ties the leap to everything SubnetReady already does.

## The leap

**27, the counterfeiters**, served by 20 (the night shift), 26 and 30 (the note), 28 (the
confession), 29 (the empty chair), 31 (the lamp) and 32 (the chain as witness).

- **Retell:** "It hires forgers to rob your subnet's scoring code, and the ones who get paid
  sign a confession that is a failing unit test."
- **Only here:** it needs a system that pays strangers for answers a program judges.
- **Changes the verbs:** from *check* to *forge*, *pass*, *refuse*, *confess*.
- **Frightening part:** a serious developer tool introduces itself with seven criminals. Kept.

### The crew

| Name | Trade | Wants | Is wrong about |
| --- | --- | --- | --- |
| Mrs. Blank | hands over nothing | to be paid for restraint | thinks nobody reads an empty page |
| Pell | copies your question back | to be told he listens well | thinks agreement is an answer |
| Ines Quick | rubbish, instantly | to be first | thinks a teller loves speed more than sense |
| Dr. Ampersand | things that are not answers: `NaN`, `true`, infinity | a category error named after him | thinks type systems are manners |
| Aunt Reams | far too much paper | not to be interrupted | thinks weight is worth |
| Hester Tally | answers she has sold before | never to pay twice | thinks every question comes round again |
| Burr | engraves until it passes | one plate nobody can refuse | thinks it is nearly finished |

And Oda, who does the work. You only learn her name if you underpay her.

## Rules kept

These protect people, so they stay.

- `scan`, `fix`, `explain`, `doctor` and `mcp` still never run anyone's code. `forge` does,
  only when you name the file, in a separate process.
- No forger is ever pointed at a live subnet. They work on a file on your machine, or on a
  local chain with development keys.
- Holes found in other people's subnets are not published here.
- No invented numbers, users or results.

## Passes

### One

Judged as a hackathon judge, a subnet owner, a security engineer, somebody on a phone, and
whoever has to maintain this.

- **Most ordinary, and what each became**
  1. The confessions looked like lint findings. Now each is a typed sheet, signed by hand, with
     the same thumbprint the ultraviolet lamp finds on the note.
  2. The code checker still spoke like the old product. It now belongs to Vernon Ten, who is
     v10 of the SDK, retired, and the man every coding agent learned from. He comments on
     whatever it finds.
  3. The best evidence, a real chain paying the crew, was in a log. It is now a banknote torn
     into the shares the chain gave out, and changing only the scoring file puts it back together.
- **Worth recording:** the seven slivers squeezing out of the note while the honest miner's
  piece grows into the whole of it. `artifacts/wild/pass-1-the-chain-paid-them.png`
- **Dull, and cut:** the severity tally, the second introduction to the code checker, and a
  toast that told you to come back later. The note now saves itself when Python arrives.
- **Broken, and fixed:** the button did nothing at first, because the banknote drawn into the
  page already had an element with that id. A test now looks for that.

### Two

Judged by somebody who had seen pass one and expected nothing new, by whoever would attack the
page, and by the crew's own standards.

- **Most ordinary, and what each became**
  1. The terminal ended in a paragraph. It now strikes the banknote there too, in coloured
     blocks, with the holes punched through to your own background.
  2. The result could be saved, and that was all. Now you can dare somebody to rob your till.
     The code travels inside the link, no server sees it, and if the seven fail there is an
     eighth chair for the person you dared.
  3. Checking signatures was a form with eight fields. It is now fourteen letters to your
     miner, three of them real, and you choose which to answer before you open them.
- And the demo video became a silent film, with intertitles, a piano written in numpy, and the
  page and the command line playing themselves. `make film` shoots it again.
- **Worth recording:** the seven confessions scrolling past in a plain terminal, and then the
  note they add up to. `artifacts/wild/pass-2-struck-in-the-terminal.png`
- **Dull, and cut:** the counts beside robbed lines (each forger's own punch is there instead),
  the payload form (folded away for whoever needs it), and numbers coloured for no reason.
- **Broken, and fixed**
  - A dare runs a stranger's code, so a hostile one could draw its own page over ours. What
    comes back from it is now rebuilt from a short list of harmless shapes.
  - Burr took the first small bribe and stopped looking, so he missed a scorer that gives the
    whole answer away one letter at a time.
  - Hester reseeded Python's random numbers and left them that way.

## Next

Three ideas that would take it further, in this order.

1. **Forgers who work in pairs.** Everything here judges one answer at a time. Two miners who agree
   with each other are invisible to it, and consensus scoring is where they live.
2. **The museum** (11), with holes in place of invented names: everything the crew has ever been
   paid through, each with the code that paid, the forgery, and the repair. Only with the owners'
   permission.
3. **A wanted poster for the eighth.** When somebody beats a dare by hand, their forgery becomes a
   forger: named, drawn, and sent to everybody's CI.
