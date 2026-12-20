import { describe, expect, it } from 'vitest';
import { priorityColor } from './types';
describe('priority colors', () => {
  it('distinguishes missing data from low priority', () => {
    expect(priorityColor(null)).not.toBe(priorityColor(0));
  });
  it('uses different colors for high and low scores', () => {
    expect(priorityColor(80)).not.toBe(priorityColor(20));
  });
});
