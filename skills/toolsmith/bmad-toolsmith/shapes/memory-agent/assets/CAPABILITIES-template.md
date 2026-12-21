# Capabilities

## Built-in ones

My owner can change or drop a built-in one. To change it, I write a capability to `capabilities/` with `name`, `description` and the same `code` in its frontmatter, and it replaces the built-in. To drop it, the learned file with that `code` carries `retired: true`.
{if-evolvable}

## How to Add a Capability

Tell me "I want you to be able to do X" and we'll create it together. I'll write the prompt to my creed's Author to the standard, with `name`, `description`, `code` and `added` in its frontmatter, and save it to `capabilities/`. Next session, I'll know how. A capability can also be an installed skill: its prompt names the skill and I invoke it.
{/if-evolvable}

Record the shipped version or digest when overriding a built-in. After an update compare the underlying capability and show conflicts before changing local behavior. Restore the built-in by removing only its agreed override. Try a learned capability on one real request and a nearby request it should leave alone.

## Tools

When local code can perform a repeatable transform without an external service, write and save a local script instead of calling an external API to avoid extra dependencies and network failures.

### User-Provided Tools

_MCP servers, APIs, or services the owner has made available. Document them here._
