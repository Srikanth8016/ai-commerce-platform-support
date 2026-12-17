import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, Loader2, Star } from "lucide-react";
import { z } from "zod";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useSubmitReview } from "@/features/reviews/hooks/use-submit-review";
import type { CustomerReviewResponse } from "@/features/reviews/types/review.types";
import { extractApiError } from "@/lib/api-client";
import { cn } from "@/lib/utils";

const reviewSchema = z.object({
  rating: z.number().int().min(1, "Select a rating.").max(5),
  title: z
    .string()
    .trim()
    .min(2, "Title must be at least 2 characters.")
    .max(200, "Title cannot exceed 200 characters."),
  comment: z
    .string()
    .trim()
    .min(5, "Review must be at least 5 characters.")
    .max(5000, "Review cannot exceed 5000 characters."),
});

type ReviewFormValues = z.infer<typeof reviewSchema>;

interface ReviewFormProps {
  productId: string;
}

export function ReviewForm({ productId }: ReviewFormProps): React.JSX.Element {
  const submitReview = useSubmitReview(productId);
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [submittedReview, setSubmittedReview] =
    React.useState<CustomerReviewResponse | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    reset,
    formState: { errors },
  } = useForm<ReviewFormValues>({
    resolver: zodResolver(reviewSchema),
    defaultValues: {
      rating: 5,
      title: "",
      comment: "",
    },
  });

  const currentRating = watch("rating");

  const onSubmit = async (values: ReviewFormValues): Promise<void> => {
    setServerError(null);
    try {
      const created = await submitReview.mutateAsync(values);
      setSubmittedReview(created);
      reset();
    } catch (error) {
      const detail = extractApiError(error);
      setServerError(detail.message || "Unable to submit review.");
    }
  };

  if (submittedReview) {
    return (
      <Card>
        <CardContent className="flex items-start gap-3 p-5">
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" aria-hidden="true" />
          <div className="space-y-1 text-sm">
            <p className="font-semibold text-foreground">
              {submittedReview.moderation_status === "approved"
                ? "Review published"
                : "Review submitted — pending moderation"}
            </p>
            <p className="text-muted-foreground">
              {submittedReview.moderation_status === "approved"
                ? "Your review is now visible on this product page."
                : "Your review has been received and will appear publicly once approved by a moderator."}
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Write a Review</CardTitle>
        <CardDescription>
          Verified-purchase status is determined automatically by the backend. New reviews may require moderation before appearing publicly.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          onSubmit={(event) => void handleSubmit(onSubmit)(event)}
          noValidate
          className="space-y-4"
        >
          {serverError ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{serverError}</span>
            </div>
          ) : null}

          <div className="space-y-1.5">
            <span className="text-sm font-medium text-foreground">Rating</span>
            <div className="flex items-center gap-1" role="radiogroup" aria-label="Rating">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  role="radio"
                  aria-checked={currentRating === star}
                  aria-label={`${star} ${star === 1 ? "star" : "stars"}`}
                  onClick={() => setValue("rating", star, { shouldValidate: true })}
                  className="rounded p-1 hover:bg-muted"
                >
                  <Star
                    className={cn(
                      "h-5 w-5",
                      star <= currentRating
                        ? "fill-amber-400 text-amber-400"
                        : "text-muted-foreground",
                    )}
                  />
                </button>
              ))}
            </div>
            {errors.rating ? (
              <p role="alert" className="text-xs font-medium text-destructive">
                {errors.rating.message}
              </p>
            ) : null}
          </div>

          <FormField id="review-title" label="Review title" error={errors.title?.message}>
            <Input
              id="review-title"
              type="text"
              placeholder="Summarize your experience"
              disabled={submitReview.isPending}
              aria-invalid={Boolean(errors.title)}
              {...register("title")}
            />
          </FormField>

          <FormField id="review-comment" label="Review" error={errors.comment?.message}>
            <textarea
              id="review-comment"
              rows={3}
              disabled={submitReview.isPending}
              aria-invalid={Boolean(errors.comment)}
              placeholder="Share what you liked or disliked about this product..."
              className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent disabled:opacity-50 aria-[invalid=true]:border-destructive"
              {...register("comment")}
            />
          </FormField>

          <Button type="submit" size="sm" disabled={submitReview.isPending}>
            {submitReview.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Submitting...</span>
              </>
            ) : (
              <span>Submit Review</span>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
