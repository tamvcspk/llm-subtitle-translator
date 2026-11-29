import { Button, Drawer, Stack, Text } from "@mantine/core";
import { useMemo, useState, type ReactNode } from "react";
import { comparePosition } from "../../lib/glossary";
import { newPair, pairsOf, type Focus } from "../../lib/relations";
import { isOutside, scopeOfRule } from "../../lib/scope";
import { PairEditor } from "./PairEditor";
import type { WorkspaceView } from "./rows";

/** The grid shows the characters with the most pairs: more than this and a cell would not stay a thumb's width on a landscape iPad. */
const MAX_CAST = 8;

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/**
 * The Matrix Grid of the Relations view (P20c, P20-GLOSSARY-WORKSPACE §4.2, from 1024 px): the main cast on both axes, and the cell
 * `(row, column)` says what the row character calls the column character. A pair with several stages shows the last one and how many
 * there are. A tap opens the pair in a sheet, the same editor the cards use; an empty cell makes the pair. Plain CSS, no chart library.
 */
export function MatrixGrid({ ws, choices }: { ws: WorkspaceView; choices: readonly Focus[] }) {
  const [open, setOpen] = useState<{ row: string; col: string } | null>(null);
  const cast = useMemo(
    () =>
      choices
        .map((choice, order) => ({ choice, order }))
        .filter(({ choice }) => choice.pairs > 0)
        .sort((x, y) => y.choice.pairs - x.choice.pairs || x.order - y.order)
        .slice(0, MAX_CAST)
        .sort((x, y) => x.order - y.order)
        .map(({ choice }) => choice.name),
    [choices],
  );
  const total = choices.filter((choice) => choice.pairs > 0).length;

  const between = (row: string, col: string) => pairsOf(ws.doc, row).filter((pair) => same(pair.partner, col));
  const opened = open ? between(open.row, open.col) : [];

  if (cast.length === 0) {
    return <Text c="dimmed">No forms of address yet: the grid fills in as soon as two characters have one. Add a partner in Cards.</Text>;
  }

  return (
    <Stack gap="sm" component="section" aria-label="Matrix Grid">
      <Text size="sm" c="dimmed">
        {`Each cell says what the character on the left calls the one above.${total > cast.length ? ` Showing the ${cast.length} characters with the most pairs of ${total}; Cards lists all.` : ""}`}
      </Text>
      <div style={{ overflowX: "auto" }}>
        <div style={{ display: "grid", gridTemplateColumns: `minmax(8rem, 10rem) repeat(${cast.length}, minmax(5.5rem, 1fr))`, gap: 4, alignItems: "stretch" }}>
          <div />
          {cast.map((name) => (
            <Text key={name} size="sm" fw={600} ta="center" style={{ overflowWrap: "anywhere" }}>
              {name}
            </Text>
          ))}
          {cast.map((row) => (
            <MatrixRow key={row}>
              <Text size="sm" fw={600} style={{ alignSelf: "center", overflowWrap: "anywhere" }}>
                {row}
              </Text>
              {cast.map((col) => {
                if (same(row, col)) return <div key={col} aria-hidden="true" style={{ minHeight: 44, background: "var(--mantine-color-default-hover)", borderRadius: 4 }} />;
                const pairs = between(row, col);
                const stages = [...pairs].sort((x, y) => comparePosition(x.rule.from, y.rule.from));
                const latest = stages[stages.length - 1];
                const form = latest ? (latest.rule[latest.self] ?? "").trim() : "";
                const outside = pairs.length > 0 && pairs.every((pair) => isOutside(scopeOfRule(ws.scope, pair.rule)));
                return (
                  <Button
                    key={col}
                    variant={pairs.length > 0 ? "light" : "subtle"}
                    color={pairs.length > 0 && form === "" ? "orange" : undefined}
                    mih={44}
                    px={4}
                    style={{ opacity: outside ? 0.5 : 1 }}
                    aria-label={pairs.length === 0 ? `${row} calls ${col}: no pair yet` : `${row} calls ${col}: ${form || "not set"}${pairs.length > 1 ? `, ${pairs.length} stages` : ""}`}
                    onClick={() => {
                      if (pairs.length === 0) ws.setDoc({ ...ws.doc, address_rules: [...(ws.doc.address_rules ?? []), newPair(row, col)] });
                      setOpen({ row, col });
                    }}
                  >
                    {pairs.length === 0 ? "+" : `${form || "—"}${pairs.length > 1 ? ` ×${pairs.length}` : ""}`}
                  </Button>
                );
              })}
            </MatrixRow>
          ))}
        </div>
      </div>

      <Drawer opened={open !== null} onClose={() => setOpen(null)} position="bottom" size="auto" title={open ? `${open.row} ⇄ ${open.col}` : ""} padding="lg" radius="lg">
        <Stack>
          {open && opened.length === 0 && <Text c="dimmed">This pair has no rule any more.</Text>}
          {open &&
            opened.map((pair) => (
              <PairEditor key={pair.index} ws={ws} focus={open.row} pair={pair} />
            ))}
          <Button variant="default" mih={44} onClick={() => setOpen(null)}>
            Done
          </Button>
        </Stack>
      </Drawer>
    </Stack>
  );
}

/** One row of the grid: its children are cells of the parent's grid, so the row is transparent to the layout. */
function MatrixRow({ children }: { children: ReactNode }) {
  return <div style={{ display: "contents" }}>{children}</div>;
}
