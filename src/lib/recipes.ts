import matter from "gray-matter";
import { Recipe } from "./types";

// Every recipe file, bundled at build time as raw text (Vite's import.meta.glob). The Worker has no
// filesystem, so content/ can't be read with fs at request time, in `cf dev` or in production.
// A recipe added or changed still needs a rebuild and deploy.
const recipeSources = import.meta.glob<string>("/content/recipes/**/*.mdx", {
  query: "?raw",
  import: "default",
  eager: true,
});

function getRecipeFiles(): [string, string][] {
  return Object.entries(recipeSources).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
}

function basename(filePath: string): string {
  return filePath.slice(filePath.lastIndexOf("/") + 1).replace(/\.mdx$/, "");
}

export function getAllRecipes(): Recipe[] {
  const sources = getRecipeFiles();
  const files = sources.map(([filePath]) => filePath);
  const recipes = sources.map(([filePath, fileContents]) => {
    const { data } = matter(fileContents);
    return {
      slug: data.slug || basename(filePath),
      title: data.title || "Untitled Recipe",
      description: data.description || "",
      source: data.source || "manual",
      sourceUrl: data.sourceUrl,
      youtubeVideoId: data.youtubeVideoId,
      image: data.image,
      category: data.category || [],
      cuisine: data.cuisine,
      prepTime: data.prepTime,
      cookTime: data.cookTime,
      totalTime: data.totalTime,
      servings: data.servings,
      ingredients: data.ingredients || [],
      instructions: data.instructions || [],
      notes: data.notes,
      author: data.author,
      dateAdded: data.dateAdded || new Date().toISOString().split("T")[0],
      datePublished: data.datePublished,
      tags: data.tags || [],
    } as Recipe;
  });

  // A shared slug would shadow one page, so fail the build instead.
  const seen = new Map<string, string>();
  recipes.forEach((r, i) => {
    const other = seen.get(r.slug);
    if (other) {
      throw new Error(`Duplicate recipe slug "${r.slug}": ${other} and ${files[i]}`);
    }
    seen.set(r.slug, files[i]);
  });

  return recipes.sort(
    (a, b) => new Date(b.dateAdded).getTime() - new Date(a.dateAdded).getTime()
  );
}

export function getRecipeBySlug(slug: string): {
  recipe: Recipe;
  content: string;
} | null {
  for (const [filePath, fileContents] of getRecipeFiles()) {
    const { data, content } = matter(fileContents);
    const fileSlug = data.slug || basename(filePath);
    if (fileSlug === slug) {
      return {
        recipe: {
          slug: fileSlug,
          title: data.title || "Untitled Recipe",
          description: data.description || "",
          source: data.source || "manual",
          sourceUrl: data.sourceUrl,
          youtubeVideoId: data.youtubeVideoId,
          image: data.image,
          category: data.category || [],
          cuisine: data.cuisine,
          prepTime: data.prepTime,
          cookTime: data.cookTime,
          totalTime: data.totalTime,
          servings: data.servings,
          ingredients: data.ingredients || [],
          instructions: data.instructions || [],
          notes: data.notes,
          author: data.author,
          dateAdded:
            data.dateAdded || new Date().toISOString().split("T")[0],
          datePublished: data.datePublished,
          tags: data.tags || [],
        } as Recipe,
        content,
      };
    }
  }
  return null;
}

export function getAllCategories(): string[] {
  const recipes = getAllRecipes();
  const categories = new Set<string>();
  recipes.forEach((r) => r.category.forEach((c) => categories.add(c)));
  return Array.from(categories).sort();
}

export function getAllSlugs(): string[] {
  return getAllRecipes().map((r) => r.slug);
}

// Route params for non-ASCII or spaced segments can arrive percent-encoded.
export function decodeParam(param: string): string {
  try {
    return decodeURIComponent(param);
  } catch {
    return param;
  }
}
