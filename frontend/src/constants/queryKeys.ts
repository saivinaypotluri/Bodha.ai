export const topicKeys = {
  all: ["topics"] as const,
  byId: (id: string) => ["topics", id] as const,
  resources: (id: string) => ["topics", id, "resources"] as const,
};

export const configKeys = {
  system: ["system_config"] as const,
};
