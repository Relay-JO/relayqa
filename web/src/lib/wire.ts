/**
 * The wire as types: each operation of the server's description (`apiSchema.ts`) by its method and its path, and what
 * it takes and answers.
 *
 * The client builds its calls from these (`apiClient.ts`), and the tests' stand-in for the server its stubs
 * (`test/fixtures.ts`), so a path, a method or a field the server renamed turns the type check red on both sides.
 */
import type { paths } from './apiSchema'

/** A method of the wire, as the description spells it. */
export type Method = 'get' | 'post' | 'put' | 'patch' | 'delete'

/** The operation a path answers for a method; never when the path answers no such method. */
export type Operation<P extends keyof paths, M extends Method> = NonNullable<paths[P][M]>

/** The paths that answer a method. */
export type PathOf<M extends Method> = { [P in keyof paths]: [Operation<P, M>] extends [never] ? never : P }[keyof paths]

/** What an operation answers when it succeeds: the JSON of its 200 or its 201, or nothing for a 204. */
export type Answer<O> = O extends { responses: { 200: { content: { 'application/json': infer A } } } } ? A
  : O extends { responses: { 201: { content: { 'application/json': infer A } } } } ? A
    : void

/** The JSON body an operation takes; never when it takes none. */
export type Body<O> = O extends { requestBody: { content: { 'application/json': infer B } } } ? B : never

/** The values of a path's braces (`{slug}`, `{code}` …); never when the path has none. */
export type PathValues<O> = O extends { parameters: { path: infer A } } ? A : never

/** The query an operation reads; never when it reads none. */
export type Query<O> = O extends { parameters: { query?: infer Q } } ? NonNullable<Q> : never

/** What a call passes beside its method and its path: each part its operation has, and no part it has not. */
export type Parts<O> = ([PathValues<O>] extends [never] ? object : { path: PathValues<O> })
  & ([Body<O>] extends [never] ? object : { body: Body<O> })
  & ([Query<O>] extends [never] ? object : { query?: Query<O> })

/** The parts as a call's last argument, left out when the operation needs none. */
export type PartsArg<O> = object extends Parts<O> ? [parts?: Parts<O>] : [parts: Parts<O>]

/** A method as a request spells it, and as a stub of the tests names it. */
export type Verb = Uppercase<Method>

/** An operation as a stub names it: its method as a request spells it, then its path as the description does. */
export type OperationKey = {
  [P in keyof paths]: { [M in Method]: [Operation<P, M>] extends [never] ? never : `${Uppercase<M>} ${P}` }[Method]
}[keyof paths]

/** What the operation a stub names answers when it succeeds. */
export type AnswerOf<K extends OperationKey> = K extends `${infer V extends Verb} ${infer P extends keyof paths}`
  ? Answer<Operation<P, Lowercase<V>>>
  : never

/** A read: an operation that only answers (`GET`), as a stub names it. */
export type ReadKey = Extract<OperationKey, `GET ${string}`>

/** A write: an operation that changes something on the server, as a stub names it. */
export type WriteKey = Exclude<OperationKey, ReadKey>
