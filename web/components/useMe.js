'use client';
import { createContext, useContext } from 'react';
export const MeContext = createContext(undefined);
export default function useMe() { return useContext(MeContext); }
