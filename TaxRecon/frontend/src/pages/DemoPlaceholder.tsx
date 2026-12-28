import { Link } from "react-router-dom";

export default function DemoPlaceholder() {
  return (
    <section className="max-w-[62ch] py-12 lg:py-16">
      <h1 className="text-3xl font-bold tracking-tight">
        The live demo is being built
      </h1>
      <p className="mt-4 text-ink-2">
        The demo workspace lands with P6b-03: a guided tour, the bucket
        summary, and exception cards that show the evidence and the approval
        gate. It follows the AI diagnosis layer (P2–P3), so what visitors try
        is the real workflow rather than a mock.
      </p>
      <p className="mt-4 text-ink-2">
        The parts that exist can be checked today: the deterministic engine,
        the GSTR-2B and register parsers, the snapshot upload API and the
        evaluated 50-case gold set are in the repository, covered by unit and
        integration tests with CI green.
      </p>
      <p className="mt-6 flex flex-wrap gap-4 text-sm">
        <Link
          to="/"
          className="font-medium text-accent underline underline-offset-2 hover:text-accent-down"
        >
          Back to the overview
        </Link>
        <a
          href="/#measured-results"
          className="font-medium text-accent underline underline-offset-2 hover:text-accent-down"
        >
          See the measured results
        </a>
      </p>
    </section>
  );
}
