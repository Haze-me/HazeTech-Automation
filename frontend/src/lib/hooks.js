import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useToast } from "../context/ToastContext";

// A change anywhere can affect counts elsewhere, so every saved change refreshes the data.
export function useSave(mutationFn, { success, onSuccess, onError } = {}) {
  const queryClient = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn,
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries();
      if (success) toast.success(success);
      onSuccess?.(data, variables);
    },
    onError: (error, variables) => {
      if (onError) onError(error, variables);
      else toast.error(error.message);
    },
  });
}

export function useDebounced(value, delay = 300) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}
