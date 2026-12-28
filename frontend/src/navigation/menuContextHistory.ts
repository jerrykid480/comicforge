export type MenuContextHistory<T extends string> = {
  navigate(context: T): T;
  replace(context: T): T;
  back(fallback: T): T;
};

/**
 * Tracks prior menu contexts independently of React rendering.
 * The caller owns presentation state and applies the returned context.
 */
export function createMenuContextHistory<T extends string>(initialContext: T): MenuContextHistory<T> {
  let current = initialContext;
  const previous: T[] = [];

  return {
    navigate(context) {
      if (context !== current) previous.push(current);
      current = context;
      return current;
    },
    replace(context) {
      current = context;
      return current;
    },
    back(fallback) {
      current = previous.pop() ?? fallback;
      return current;
    },
  };
}
