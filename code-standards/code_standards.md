# Python + FastAPI — Overall Best Practices

## Project Structure

1. Follow a clear layered architecture: **Controller → Service → Repository → Database**.
2. Keep each layer responsible for one specific concern.
3. Keep `main.py` focused on application initialization.
4. Maintain the routes configurations in the `routes.py`.
4. Keep database configuration inside the `database` layer.
5. Organize code into modules based on functionality.
6. Keep test code separate from application code under tests.
8. Avoid putting business logic directly in controllers.
9. Avoid putting database logic directly in services or controllers.
10. Avoid creating unnecessary layers for very simple functionality.

## Naming

11. Use **lowercase `snake_case`** for folder names.
12. Use **lowercase `snake_case`** for Python file names.
13. Use **lowercase `snake_case`** for functions.
14. Use **lowercase `snake_case`** for variables.
15. Use **`UPPER_SNAKE_CASE`** for constants.
16. Use **`PascalCase`** for classes.
17. Use **`PascalCase`** for Pydantic models.
18. Use descriptive and meaningful names.
19. Avoid unclear names such as `data`, `temp`, `obj`, `x`, and `helper`.
20. Avoid mixing naming conventions within the same project.
21. Use `is_`, `has_`, and `can_` for boolean variables.
22. Use `_at` for timestamp fields such as `created_at` and `updated_at`.
23. Use `<entity>_id` for foreign-key fields.
24. Use descriptive API schema names such as `EmployeeCreateRequest` and `EmployeeResponse`.

## Python Code

25. Follow **PEP 8** coding conventions.
26. Use type hints for function parameters and return values.
27. Keep functions small and focused on one responsibility.
28. Avoid deeply nested conditions.
29. Avoid unnecessary global variables.
30. Use constants instead of hardcoding repeated values.
31. Use list/dict/set comprehensions when they improve readability.
32. Use context managers for resources such as database connections and files.
33. Avoid duplicate code.
34. Follow the **DRY — Don't Repeat Yourself** principle. (Code Reuse)
35. Prefer readable code over clever code.
36. Write docstrings for all the functions while defining a function above the function definition.
37. Avoid unnecessary comments; write self-explanatory code.
38. Keep line length and formatting consistent.
39. Use modern Python features appropriate to your supported Python version.
40. Don't ignore type-checking or linting errors without a reason.

## Controller Layer

41. Keep controllers responsible for HTTP/API concerns.
42. Validate incoming request data using Pydantic.
43. Use appropriate HTTP methods.
44. Use appropriate HTTP status codes.
45. Use `response_model` for clearly defined API responses.
46. Keep controllers thin.
47. Call the service layer instead of directly calling repositories.
48. Don't write SQL queries inside controllers.
49. Don't put complex business logic inside controllers.
50. Don't expose internal exceptions directly to API clients.

## Service Layer

51. Keep business logic inside the service layer.
52. Keep services independent of HTTP-specific logic where possible.
53. Let services coordinate multiple repository operations when required.
54. Validate business rules in the service layer.
55. Avoid database-specific SQL inside services.
56. Avoid returning framework-specific responses from business logic.
57. Keep service functions focused and testable.
58. Reuse common business logic instead of duplicating it across APIs.

## Repository Layer

59. Keep database operations inside repositories.
60. Use parameterized SQL queries or Type ORM.
61. Never concatenate user input directly into SQL.
62. Keep SQL separate from business logic.
63. Handle database transactions explicitly.
64. Close database resources safely.
65. Don't return database cursors to the service layer.
66. Return well-defined data structures or models.
67. Keep repository functions focused on data access.
68. Avoid HTTP-related logic inside repositories.

## Validation

69. Use Pydantic for request validation.
70. Use separate schemas for create, update, and response operations when their requirements differ.
71. Define field constraints using Pydantic validation.
72. Validate data at the API boundary.
73. Don't rely only on API validation for business rules.
74. Never expose sensitive fields in response models.
75. Validate IDs, emails, dates, enums, pagination parameters, and other user-controlled inputs.

## Database

76. Keep database credentials outside source code.
77. Use environment variables for configuration.
78. Use connection pooling in production where appropriate.
79. Use transactions for related database operations.
80. Configure database connection and query timeouts.
81. Use indexes for frequently queried columns where justified.
82. Use foreign keys and database constraints to protect data integrity.
83. Avoid unnecessary database queries.
84. Avoid N+1 query patterns.
85. Use migrations for database schema changes.
86. Never modify production schema manually without a controlled migration process.

## Configuration & Security

87. Store secrets in environment variables or a proper secret manager.
88. Never commit `.env` files containing real credentials.
89. Maintain a `.env.example` file.
90. Add `.env` to `.gitignore`.
91. Use separate configurations for development, testing, and production.
92. Never log passwords, tokens, API keys, or database credentials.
93. Use least-privilege database and cloud credentials.
94. Validate required environment variables during application startup.
95. Keep security configuration centralized.
96. Never hardcode API keys, passwords, JWT secrets, or cloud credentials.

## Error Handling

97. Handle expected errors explicitly.
98. Use meaningful application-specific exceptions where appropriate.
99. Return appropriate HTTP status codes.
100. Use centralized exception handling for consistent API errors.
101. Don't expose stack traces to clients.
102. Don't expose SQL errors or internal infrastructure details to clients.
103. Log unexpected exceptions with sufficient diagnostic context.
104. Don't use `except Exception` indiscriminately.
105. Don't silently ignore exceptions.

## Logging

106. Use Python's `logging` module instead of `print()`.
107. Use appropriate log levels: `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `CRITICAL`.
108. Log important application events.
109. Log unexpected failures with stack traces where appropriate.
110. Never log passwords, tokens, secrets, or sensitive personal information.
111. Avoid logging complete request bodies by default.
112. Configure logging centrally.

## Async Programming

113. Use `async def` when the underlying operations are genuinely asynchronous.
114. Don't put blocking operations directly inside asynchronous functions.
115. Use asynchronous database/network clients when an async architecture requires them.
116. Don't use `async` simply because it is available.
117. Keep synchronous and asynchronous code usage consistent.

## API Design

118. Follow REST conventions consistently.
119. Use nouns for resource endpoints.
120. Use plural resource names such as `/employees`.
121. Use API versioning such as `/api/v1`.
122. Use HTTP methods according to their intended semantics.
123. Return consistent response structures.
124. Use pagination for large collections.
125. Validate pagination limits.
126. Provide meaningful error responses.
127. Document request and response models.
128. Use OpenAPI/Swagger documentation.
129. Don't expose internal database structures unnecessarily.

## Testing

130. Use `pytest` for automated testing.
131. Test controllers/API endpoints.
132. Test service business logic.
133. Test repository/database operations separately.
134. Test successful scenarios.
135. Test validation failures.
136. Test not-found scenarios.
137. Test authorization failures.
138. Test database failures.
139. Use mocks where appropriate for unit tests.
140. Use a dedicated test database/environment for integration tests.
141. Never run tests against production data.
142. Maintain tests as part of feature development.

## Code Quality

143. Use a formatter such as **Ruff**.
144. Use a linter such as **Ruff**.
145. Use static type checking such as **mypy** or another suitable type checker.
146. Run linting before committing code.
147. Run automated tests before merging code.
148. Keep functions and modules reasonably small.
149. Remove unused imports and dead code.
150. Avoid unnecessary dependencies.
151. Keep dependencies updated and reviewed.
152. Use dependency locking/version control appropriate to your project.

## Git & Team Standards

153. Use meaningful branch names.
154. Use meaningful commit messages.
155. Keep commits focused on one logical change.
156. Don't commit secrets.
157. Don't commit generated files unnecessarily.
158. Require code review for production changes.
159. Run automated tests and linting in CI/CD.
160. Protect the main/production branch.

## Documentation

161. Maintain a clear `README.md`.
162. Document how to install the project.
163. Document how to configure environment variables.
164. Document how to run the application.
165. Document how to run tests.
166. Document API conventions.
167. Document important architectural decisions.
168. Document deployment requirements.
169. Keep documentation updated when behavior changes.

## Production

170. Don't use `--reload` in production.
171. Configure proper application logging.
172. Configure health-check endpoints.
173. Use environment-specific configuration.
174. Use production-grade database connection management.
175. Configure appropriate worker/process scaling.
176. Monitor application errors and performance.
177. Monitor database performance.
178. Implement authentication and authorization where required.
179. Apply rate limiting where appropriate.
180. Use HTTPS in production.
181. Keep dependencies and base images patched.
182. Use CI/CD to automate testing and deployment.

## Core Architecture Rule

For this project, keep the responsibility flow as:

```text
Request
   ↓
Controller
   ↓
Service
   ↓
Repository
   ↓
Database
```

And the reverse for the result:

```text
Database
   ↓
Repository
   ↓
Service
   ↓
Controller
   ↓
Response
```

The **Controller handles HTTP**, the **Service handles business logic**, the **Repository handles data access**, and the **Database layer handles connection/configuration**. This separation should be the core standard for the architecture.
