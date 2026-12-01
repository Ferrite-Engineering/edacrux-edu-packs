# Your first regression

**Tool:** SimCrux · **Time:** ~45 minutes · **Files:** `src/alu4.v`, `tb/tb_alu.v`, `simcrux.yaml`

Verification is a loop: run a suite of tests, look at what passed and what
failed, fix the design or the test, run again. Before you can debug a *failing*
regression you should know exactly what a *clean* one looks like. That is this
lab.

## Setup

```
./build.sh                      # run the regression
```

`fixtures/results.json` is the recorded result of that run, the pack's
own summary, which you read in any text editor.

To run the same suite in SimCrux (Icarus Verilog must be installed):

1. Choose **File → Open Config…** and select `simcrux.yaml` in this folder.
2. Choose **Tools → Run Regression** (or press F5). Each of the six checks
   appears as its own row on the dashboard, named as in `results.json`.

Every question below can be answered from either one.

The design under test is a 4-function ALU (`src/alu4.v`): add, subtract, AND, OR.
The suite (`tb/tb_alu.v`) is six directed tests.

## 1. Read the summary

The `summary` block at the end of `results.json` holds the totals; in
SimCrux, count the rows and their statuses. Answer:

- How many tests ran?
- How many passed? How many failed?

A directed regression's headline is a single fraction: passed / total. Here it
should be **6 / 6**.

## 2. What is a directed test?

Open `tb/tb_alu.v` and read the `check` calls. Each one:

- drives known inputs (`a`, `b`, `op`),
- names an expected output,
- and the testbench compares and records PASS or FAIL automatically.

That is a *directed* test: you, the engineer, chose the case and the answer. Pick
one, say `add_carry`, and confirm you can see, in the RTL, why 15 + 1 should be
16 and why the result needs five bits.

## 3. Read a single test

On the dashboard, or in `results.json`, find the test named **`sub_zero`**.

- What is its outcome?
- What was it checking? (Find it in the testbench.)

Being able to go from "the dashboard shows this test" to "here is the case it
covers" is the everyday move of a verification engineer.

## 4. Make it fail: on purpose

The best way to understand green is to break it. In `src/alu4.v`, change the
subtract case (`op == 2'd1`) to `a + b`. Run `./build.sh` again, or choose
**Tools → Run Regression** again in SimCrux, which recompiles the design
for every run.

- Which test(s) go red? Why exactly those and not the others?
- Put the `-` back. Run it again. All green again.

This is the whole loop in miniature: a change, a red test that points straight at
it, a fix, green.

## What you should be able to do now

Run a regression, read its summary and per-test status, connect a test on the
dashboard to the case it covers, and recognise, and break on purpose, a clean
run. Every SimCrux lab from here is a harder version of this loop.
