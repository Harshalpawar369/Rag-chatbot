export type Role = "user" | "assistant";
export interface Message { id: string | number; role: Role; content: string }
export interface Conversation { id: string; title: string; created_at: string }
export interface Doc { id: string; filename: string; chunks: number; created_at: string }
export interface User { id: string; email: string }
