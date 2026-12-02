import { Tabs } from "@mantine/core";

export interface SubTab<T extends string> {
  value: T;
  label: string;
}

/**
 * The second row of tabs inside a page (UX §6.8): folder tabs, so they do not read as the route tabs above them. Each is as wide as
 * its own words, the chosen one is a framed tab that opens into the content below, and on a narrow screen a long label wraps onto a
 * second line: no tab is ever cut off or pushed out of sight. The look is `.subtabs-*` in styles.css.
 */
export function SubTabs<T extends string>({
  label,
  value,
  tabs,
  onChange,
}: {
  label: string;
  value: T;
  tabs: readonly SubTab<T>[];
  onChange: (value: T) => void;
}) {
  return (
    <Tabs
      variant="unstyled"
      value={value}
      onChange={(next) => {
        if (next !== null && next !== value) onChange(next as T);
      }}
      classNames={{ list: "subtabs-list", tab: "subtabs-tab", tabLabel: "subtabs-label" }}
    >
      <Tabs.List aria-label={label}>
        {tabs.map((tab) => (
          <Tabs.Tab key={tab.value} value={tab.value}>
            {tab.label}
          </Tabs.Tab>
        ))}
      </Tabs.List>
    </Tabs>
  );
}
