/** What the page "Home" decides over its one answer: the count of the urgent tasks in its head; and a search's match, which the strips read. */
import { priorityOf, type Task } from './myTasks'

/** Return whether a text holds what was typed, whatever its case; nothing typed matches everything. */
export function matches(text: string, typed: string): boolean {
  const wanted = typed.trim().toLowerCase()
  return wanted === '' || text.toLowerCase().includes(wanted)
}

/** Return how many of the tasks are urgent. */
export function urgentCount(tasks: Task[]): number {
  return tasks.filter((task) => priorityOf(task.row) === 'urgent').length
}
