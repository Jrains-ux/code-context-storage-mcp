# Run Evaluation

1. Load a versioned golden set and validate every case has repository, commit,
   tool version, operation, and read-only arguments.
2. Start the supplied MCP client command and initialize the stdio session.
3. Invoke each case tool with its original arguments. Record timestamps, status,
   truncation fields, evidence references, and protocol error code.
4. Compare returned status and expected identifiers. Preserve unsupported and
   degraded outcomes.
5. Write a result JSON and validate it before publishing its report path.

The runner does not infer answers or issue write operations. Confirmation cases
must include an actor, evidence references, and CAS result before they pass.
