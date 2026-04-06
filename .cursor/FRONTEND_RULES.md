# Frontend Rules — React + TypeScript
# Stack: React 18 · TypeScript · Vite · TailwindCSS · React Query · Zustand · React Hook Form · Zod

---

## 1. Project Structure

- **ALWAYS** follow this exact folder structure. No exceptions:

```
src/
├── app/
│   ├── App.tsx              # Root component, providers, router outlet
│   ├── router.tsx           # createBrowserRouter, route definitions
│   └── providers.tsx        # QueryClientProvider, AuthProvider, ThemeProvider
├── components/
│   ├── ui/                  # Primitive components: Button, Input, Badge, Modal, Skeleton
│   └── shared/              # Composed components used across 2+ features
├── features/
│   ├── auth/                # Login, OAuth callback, token refresh logic
│   ├── topics/              # Topic list, create, manage, user access management
│   ├── resources/           # Upload, list, delete, ingestion status polling
│   ├── ask/                 # Ask Mode chat interface
│   ├── learn/               # Learn Mode module viewer + per-module mini quiz
│   ├── quiz/                # Quiz Mode flow, difficulty selector, results screen
│   ├── leaderboard/         # Topic leaderboard display
│   ├── awards/              # Awards gallery, earned vs locked states
│   ├── pomodoro/            # Timer widget, music, session tracking
│   └── admin/               # Config panel, user management, topic assignment
├── hooks/                   # Custom hooks shared across features
├── lib/
│   ├── api.ts               # Axios instance, interceptors, token refresh
│   ├── queryClient.ts       # React Query client configuration
│   └── utils.ts             # Pure utility functions
├── stores/                  # Zustand stores, one per domain
├── types/
│   ├── api.ts               # API response/request types mirroring backend schemas
│   └── index.ts             # Shared domain types
└── constants/               # Enums, static config, query keys
```

- **ALWAYS** co-locate the component, its hooks, its local types, and its tests within the same feature folder.
- **NEVER** create a `components/` folder inside a feature for a single component. Keep it flat within the feature unless there are 3+ sub-components.
- **NEVER** create circular imports between features. Features may only import from `components/`, `hooks/`, `lib/`, `stores/`, `types/`, and `constants/`.

---

## 2. TypeScript

- **ALWAYS** enable `strict: true` in `tsconfig.json`. No exceptions, no overrides.
- **NEVER** use `any`. Use `unknown` and narrow with type guards, or define explicit interfaces.
- **ALWAYS** define API types in `src/types/api.ts` that exactly mirror backend Pydantic response schemas. Keep both in sync.
- **ALWAYS** use `const` enums or union literal types for modes, roles, statuses, and difficulty levels. Never compare raw magic strings:
  ```ts
  type Mode = 'ask' | 'learn' | 'quiz'
  type Role = 'admin' | 'user'
  type ResourceStatus = 'pending' | 'processing' | 'ready' | 'failed'
  type Difficulty = 'beginner' | 'intermediate' | 'advanced'
  ```
- **ALWAYS** derive TypeScript types from Zod schemas using `z.infer<typeof schema>`. Never duplicate type definitions:
  ```ts
  const topicCreateSchema = z.object({ name: z.string().min(1).max(100) })
  type TopicCreateInput = z.infer<typeof topicCreateSchema>
  ```
- **NEVER** use type assertions (`as SomeType`) as a substitute for proper typing. Only assert when you can prove correctness and leave a comment explaining why.
- **ALWAYS** type all component props explicitly. Never use `React.FC` — it hides `children` typing issues. Use plain function signatures:
  ```ts
  function TopicCard({ topic, onSelect }: { topic: Topic; onSelect: (id: string) => void }) {}
  ```

---

## 3. React Patterns

- **ALWAYS** use functional components. Never class components.
- **ALWAYS** use `React.lazy` + `Suspense` for route-level code splitting. Every feature's page component is lazy-loaded:
  ```ts
  const QuizPage = React.lazy(() => import('@/features/quiz/QuizPage'))
  ```
- **NEVER** fetch data directly in a component with `useEffect` + `fetch`. Use React Query's `useQuery` and `useMutation` exclusively.
- **ALWAYS** handle all three async states explicitly in every data-fetching component: loading skeleton (not spinner), success content, error state with a retry action.
- **NEVER** use index as a `key` prop in lists that can be reordered or filtered. Always use stable unique IDs.
- **ALWAYS** use `useId()` for form element ID/label association. Never manually generate IDs.
- **ALWAYS** wrap pure child components that receive stable props in `React.memo` — leaderboard rows, resource list items, quiz answer cards. Only apply after confirming the re-render is a problem via React DevTools Profiler.
- **NEVER** define component functions inside another component's render body. Always define them at module level or use `useCallback`.

---

## 4. State Management

### Zustand (UI State Only)

- **ALWAYS** create one Zustand store per domain. No monolithic global store:
  - `useTopicStore` — `currentTopicId`, `currentMode`
  - `usePomodoroStore` — `timerState`, `musicSelection`, `sessionCount`, `isRunning`
  - `useUIStore` — modal open states, sidebar collapsed
  - `useAuthStore` — `user`, `accessToken` (in-memory only)
- **ALWAYS** use Zustand's `immer` middleware for stores with nested object updates.
- **ALWAYS** use Zustand's `persist` middleware with `localStorage` for Pomodoro preferences and UI preferences only.
- **NEVER** store server data (topic list, quiz results, resources) in Zustand. That is React Query's domain.
- **NEVER** store auth tokens in `localStorage` via Zustand persist. Access tokens live in memory only.

### React Query (Server State Only)

- **ALWAYS** define query keys as typed constants in `src/constants/queryKeys.ts`. Never write inline string arrays:
  ```ts
  export const topicKeys = {
    all: ['topics'] as const,
    byId: (id: string) => ['topics', id] as const,
    resources: (id: string) => ['topics', id, 'resources'] as const,
    chunks: (id: string) => ['topics', id, 'chunks'] as const,
  }
  ```
- **ALWAYS** set `staleTime` per query based on change frequency:
  - Topic list: `5 * 60 * 1000` (5 min)
  - Leaderboard: `30 * 1000` (30 sec)
  - System config: `10 * 60 * 1000` (10 min)
  - Resource status during ingestion: `3000` (3 sec, with `refetchInterval`)
- **ALWAYS** use `useMutation` with `onSuccess` invalidating the correct query keys.
- **ALWAYS** use optimistic updates for fast-feedback actions (resource deletion, quiz answer submission).
- **ALWAYS** use `useInfiniteQuery` for paginated lists (leaderboard, resource list, quiz history).

---

## 5. Routing

- **ALWAYS** use React Router v6 with `createBrowserRouter` and `RouterProvider`.
- **ALWAYS** protect routes with a `<ProtectedRoute>` component that checks auth state and redirects unauthenticated users to `/login`.
- **ALWAYS** preserve the originally requested URL in a `redirect` query param on auth redirect, and restore it after successful login:
  ```ts
  navigate(`/login?redirect=${encodeURIComponent(location.pathname)}`)
  ```
- **ALWAYS** create a `<RequireAdmin>` route wrapper that renders a forbidden page for non-admins instead of null.
- **ALWAYS** create a `<RequireTopicAccess topicId={id}>` wrapper that verifies access before rendering topic content.
- **NEVER** use nested routes deeper than 3 levels. Flatten the structure if needed.
- **ALWAYS** add a `404` catch-all route that renders a styled not-found page with a navigation link.

---

## 6. API Layer

- **ALWAYS** create a single Axios instance in `src/lib/api.ts` with the base URL from environment variables.
- **ALWAYS** attach the access token via a request interceptor, not in individual call sites.
- **ALWAYS** implement silent token refresh in the response interceptor: on `401`, attempt one refresh token call, retry the original request, and log out only if refresh also fails.
- **NEVER** write raw `axios.get` or `fetch` calls in components or hooks. Always call typed API functions defined in feature-level `api.ts` files (e.g., `src/features/topics/api.ts`).
- **ALWAYS** type all API function return types explicitly. No implicit `any` from Axios responses:
  ```ts
  async function fetchTopics(): Promise<ApiResponse<Topic[]>> {
    const { data } = await api.get<ApiResponse<Topic[]>>('/topics')
    return data
  }
  ```

---

## 7. Forms

- **ALWAYS** use React Hook Form + Zod for all forms. Never manage form state manually with `useState`.
- **ALWAYS** validate on the client with constraints matching the backend (max length, required, file type, file size). Client validation is UX; server validation is truth.
- **ALWAYS** disable the submit button while the mutation is in flight. Show a loading indicator inside the button, not a full-page overlay.
- **NEVER** clear form errors on re-render. Errors persist until the user corrects the field.
- **ALWAYS** use `register`, `formState.errors`, and `handleSubmit` from React Hook Form. Never create controlled inputs manually with `useState` + `onChange`.

---

## 8. File Upload

- **ALWAYS** use `react-dropzone` for upload components. Show accepted file types and size limits prominently.
- **ALWAYS** validate file type and size on the client before sending to the API. Reject unsupported types immediately with a clear message.
- **ALWAYS** show per-file upload progress using Axios `onUploadProgress`.
- **ALWAYS** after upload success, poll `/resources/{id}/status` using `useQuery` with `refetchInterval: 3000` until status is `ready` or `failed`. Stop polling on terminal status.
- **ALWAYS** show a distinct visual status per file: pending, uploading, processing, ready, failed. Use icon + label, not color alone.
- **NEVER** allow the user to enter Ask, Learn, or Quiz mode if any resource in the topic is still in `processing` status. Show a banner indicating processing is in progress.

---

## 9. Role-Based UI

- **ALWAYS** create a `<RequireAdmin>` wrapper component that renders `null` (or a forbidden message) for non-admin users.
- **NEVER** rely on frontend role checks as a security mechanism. They are UX convenience only. The backend always re-verifies independently.
- **ALWAYS** hide admin-only UI elements (delete buttons, config panels, user assignment) using the role from the auth store, not from a prop.
- **ALWAYS** redirect to `/forbidden` — not `/` or `/login` — when a user navigates to a route they don't have access to.

---

## 10. Modes — Ask, Learn, Quiz

### Ask Mode
- **ALWAYS** maintain conversation history in component state (not React Query). Send full history on each API call.
- **ALWAYS** show typing indicator while waiting for the LLM response.
- **ALWAYS** display the source resource name alongside each answer as a citation badge.
- **ALWAYS** show an out-of-scope warning in a distinct callout style when the API indicates the question is outside the topic KB.
- **NEVER** allow sending a new message while a previous one is still loading.

### Learn Mode
- **ALWAYS** first fetch and display the module list for the topic. Never auto-load the first module.
- **ALWAYS** show a mini quiz (3 questions) at the end of each module before unlocking the next. Never skip it.
- **ALWAYS** show module completion progress (e.g., "Module 3 of 7") in the header.
- **ALWAYS** persist module completion state per topic in `localStorage` keyed by `{userId}:{topicId}:modules`. Users should not lose progress on refresh.

### Quiz Mode
- **ALWAYS** let the user select difficulty (Beginner / Intermediate / Advanced) and question count before generating.
- **ALWAYS** show questions one at a time. Never show all questions at once.
- **ALWAYS** show a progress bar (e.g., "Question 4 of 10").
- **ALWAYS** reveal the correct answer and the source citation after the user submits each answer.
- **ALWAYS** show the full results breakdown on completion: score, per-question correctness, citations, and any awards earned.
- **NEVER** allow navigation back to a previously answered question mid-quiz.

---

## 11. Pomodoro Widget

- **ALWAYS** implement the Pomodoro timer as a floating widget that persists across mode switches within a topic.
- **ALWAYS** keep timer state in `usePomodoroStore` (Zustand). Timer continues running when the user navigates between modes.
- **ALWAYS** generate music via Web Audio API only. No external audio files, no CDN dependencies:
  - Brown noise: filtered noise buffer, looped
  - Lo-fi chords: layered sine oscillators in C major
  - Rain: band-pass filtered white noise
- **ALWAYS** play a soft chime (synthesized via Web Audio API) at the end of each focus and break session.
- **ALWAYS** log completed Pomodoro sessions to the backend `POST /pomodoro/log` with topic ID and session type.
- **NEVER** auto-start the next session. Always prompt the user to start.

---

## 12. Leaderboard

- **ALWAYS** scope the leaderboard to the currently selected topic. Never show a global cross-topic leaderboard to regular users.
- **ALWAYS** show the current user's rank even if they are not in the top 10.
- **ALWAYS** show weekly and all-time views as tabs. Default to weekly.
- **ALWAYS** display score breakdown on hover: quiz sessions, difficulty weights, accuracy.
- **ALWAYS** use `useInfiniteQuery` for scrollable leaderboard lists beyond top 10.

---

## 13. Awards

- **ALWAYS** evaluate award eligibility on the backend after each triggering event (quiz complete, pomodoro complete, first question asked). Never evaluate on the frontend.
- **ALWAYS** show a toast notification when a new award is earned mid-session.
- **ALWAYS** show locked awards as greyed-out cards with the earn condition visible.
- **NEVER** show award earn dates for locked awards.

---

## 14. Sketch UI — Design System Rules

- **ALWAYS** define all design tokens in `tailwind.config.ts` as custom extensions. Never use magic hex values inline in components:
  ```ts
  colors: {
    ink: '#1c1917',
    cream: '#faf8f2',
    paper: '#fffef7',
    accent: { yellow: '#fde047', coral: '#fb7185', mint: '#4ade80', sky: '#60a5fa', lavender: '#c084fc' }
  }
  ```
- **ALWAYS** use `Caveat` (700 weight) for display headings, `Kalam` (400 weight) for body text. Load via Google Fonts with `font-display: swap` and `rel="preconnect"`.
- **ALWAYS** apply the sketch border style via a custom Tailwind plugin class `.sketch-box`: asymmetric `border-radius` + 3px offset `box-shadow` with no blur.
- **ALWAYS** use contextual loading skeletons that match the shape of the content loading. Never generic spinners in content areas.
- **ALWAYS** implement illustrated empty states with a doodle SVG and a clear call-to-action button. Never show a blank area or plain "No data." text.
- **NEVER** use color as the only differentiator for status. Always pair color with an icon or label.
- **ALWAYS** ensure all interactive elements meet WCAG AA color contrast (4.5:1 for normal text, 3:1 for large text).
- **ALWAYS** support keyboard navigation. All interactive elements must be reachable and operable via keyboard. Focus ring must be visible and styled.
- **ALWAYS** add `aria-label` to icon-only buttons, `role="status"` to live regions (chat responses, timer), and `aria-live="polite"` to dynamic status updates.
