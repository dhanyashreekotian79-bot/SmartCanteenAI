import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Calculator, Edit2, ImagePlus, Plus, Trash2 } from "lucide-react";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { DataTable, type DataTableColumn } from "@/components/shared/DataTable";
import { DietaryBadge, StatusBadge } from "@/components/shared/StatusBadges";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { adminApi, type RecipeCalcLine } from "@/services/adminApi";
import { api } from "@/services/api";
import { formatCurrency } from "@/lib/utils";
import type { FoodItem } from "@/types/api";

export function AdminMenuPage() {
  const { toast } = useToast();
  const qc = useQueryClient();

  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<FoodItem | null>(null);
  const [deactivateTarget, setDeactivateTarget] = useState<FoodItem | null>(null);

  const [recipeFood, setRecipeFood] = useState<FoodItem | null>(null);
  const [recipeLines, setRecipeLines] = useState<{ ingredient_id: number; quantity_required: string; unit: string }[]>([]);
  const [calcQty, setCalcQty] = useState(25);
  const [calcResult, setCalcResult] = useState<RecipeCalcLine[] | null>(null);

  const [form, setForm] = useState({
    category_id: "1",
    name: "",
    description: "",
    price: "",
    dietary_type: "VEG",
    prep_time_minutes: "10",
    available_quantity: "",
    is_available: true,
    is_special: false,
    is_featured: false,
  });

  const catsQuery = useQuery({ queryKey: ["categories"], queryFn: api.categories });
  const foodsQuery = useQuery({
    queryKey: ["admin-menu-list"],
    queryFn: () => api.foodItems({ page: 1, page_size: 100 }),
  });
  const ingsQuery = useQuery({ queryKey: ["admin-ingredients"], queryFn: adminApi.ingredients });

  const openCreate = () => {
    setEditing(null);
    setForm({
      category_id: String(catsQuery.data?.[0]?.id ?? 1),
      name: "",
      description: "",
      price: "",
      dietary_type: "VEG",
      prep_time_minutes: "10",
      available_quantity: "",
      is_available: true,
      is_special: false,
      is_featured: false,
    });
    setEditOpen(true);
  };

  const openEdit = (item: FoodItem) => {
    setEditing(item);
    setForm({
      category_id: String(item.category_id),
      name: item.name,
      description: item.description ?? "",
      price: String(item.price),
      dietary_type: item.dietary_type,
      prep_time_minutes: String(item.prep_time_minutes),
      available_quantity: item.available_quantity != null ? String(item.available_quantity) : "",
      is_available: item.is_available,
      is_special: item.is_special,
      is_featured: item.is_featured,
    });
    setEditOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        category_id: Number(form.category_id),
        name: form.name.trim(),
        description: form.description.trim() || null,
        price: Number(form.price),
        dietary_type: form.dietary_type,
        prep_time_minutes: Number(form.prep_time_minutes) || 10,
        available_quantity: form.available_quantity ? Number(form.available_quantity) : null,
        is_available: form.is_available,
        is_special: form.is_special,
        is_featured: form.is_featured,
      };
      return editing ? adminApi.updateFood(editing.id, payload) : adminApi.createFood(payload);
    },
    onSuccess: () => {
      toast({ title: editing ? "Menu item updated" : "Menu item added", variant: "success" });
      setEditOpen(false);
      void qc.invalidateQueries({ queryKey: ["admin-menu-list"] });
      void qc.invalidateQueries({ queryKey: ["admin-dashboard"] });
    },
    onError: (err) => toast({ title: "Save failed", description: err.message, variant: "error" }),
  });

  const availMutation = useMutation({
    mutationFn: ({ id, avail }: { id: number; avail: boolean }) => adminApi.setAvailability(id, avail),
    onSuccess: () => {
      toast({ title: "Availability updated", variant: "success" });
      void qc.invalidateQueries({ queryKey: ["admin-menu-list"] });
    },
  });

  const deactivateMutation = useMutation({
    mutationFn: (id: number) => adminApi.deactivateFood(id),
    onSuccess: () => {
      toast({ title: "Item deactivated", variant: "info" });
      setDeactivateTarget(null);
      void qc.invalidateQueries({ queryKey: ["admin-menu-list"] });
    },
  });

  const uploadImg = useMutation({
    mutationFn: ({ id, file }: { id: number; file: File }) => adminApi.uploadFoodImage(id, file),
    onSuccess: () => {
      toast({ title: "Food image uploaded", variant: "success" });
      void qc.invalidateQueries({ queryKey: ["admin-menu-list"] });
    },
    onError: (err) => toast({ title: "Upload failed", description: err.message, variant: "error" }),
  });

  const openRecipe = async (item: FoodItem) => {
    setRecipeFood(item);
    setCalcResult(null);
    try {
      const rec = await adminApi.getRecipe(item.id);
      setRecipeLines(
        rec.lines.map((l) => ({
          ingredient_id: l.ingredient_id,
          quantity_required: String(l.quantity_required),
          unit: l.unit,
        }))
      );
    } catch {
      setRecipeLines([]);
    }
  };

  const saveRecipeMutation = useMutation({
    mutationFn: () =>
      adminApi.saveRecipe(
        recipeFood!.id,
        recipeLines.map((l) => ({
          ingredient_id: Number(l.ingredient_id),
          quantity_required: Number(l.quantity_required),
          unit: l.unit,
        }))
      ),
    onSuccess: () => {
      toast({ title: "Recipe saved", variant: "success" });
      void qc.invalidateQueries({ queryKey: ["admin-menu-list"] });
    },
    onError: (err) => toast({ title: "Recipe save failed", description: err.message, variant: "error" }),
  });

  const runCalc = async () => {
    if (!recipeFood) return;
    try {
      const res = await adminApi.calcRecipe(recipeFood.id, calcQty);
      setCalcResult(res);
    } catch (err) {
      toast({ title: "Calculation failed", description: err instanceof Error ? err.message : "Error", variant: "error" });
    }
  };

  const columns: DataTableColumn<FoodItem>[] = [
    {
      key: "name",
      header: "Dish",
      render: (r) => (
        <div className="flex items-center gap-3">
          <div>
            <p className="font-semibold text-forest">{r.name}</p>
            <p className="text-[11px] text-charcoal-subtle">{r.category?.name} · {r.prep_time_minutes} min</p>
          </div>
        </div>
      ),
    },
    { key: "diet", header: "Dietary", render: (r) => <DietaryBadge type={r.dietary_type} /> },
    { key: "price", header: "Price", render: (r) => <span className="font-bold tabular-nums">{formatCurrency(r.price)}</span> },
    {
      key: "status",
      header: "Availability",
      render: (r) => (
        <button type="button" onClick={() => availMutation.mutate({ id: r.id, avail: !r.is_available })}>
          <StatusBadge status={r.is_available ? "ACTIVE" : "UNAVAILABLE"} />
        </button>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Button variant="outline" size="sm" onClick={() => void openRecipe(r)} title="Edit recipe">
            <BookOpen className="h-3.5 w-3.5" />
            Recipe
          </Button>
          <label className="inline-flex h-8 cursor-pointer items-center justify-center rounded-md border border-forest/20 bg-white px-2.5 text-forest hover:bg-cream" title="Upload image">
            <ImagePlus className="h-3.5 w-3.5" />
            <input
              type="file"
              accept=".jpg,.jpeg,.png,.webp"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) uploadImg.mutate({ id: r.id, file });
              }}
            />
          </label>
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={() => openEdit(r)}>
            <Edit2 className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="icon" className="h-8 w-8 text-danger" onClick={() => setDeactivateTarget(r)}>
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Menu &amp; Recipes</h1>
          <p className="text-sm text-charcoal-muted">
            Full CRUD for food items, image uploads, availability toggles, and ingredient recipes.
          </p>
        </div>
        <Button onClick={openCreate} className="rounded-full">
          <Plus className="h-4 w-4" />
          Add Food Item
        </Button>
      </div>

      <DataTable columns={columns} rows={foodsQuery.data?.items ?? []} emptyMessage="No food items found." />

      {/* Create / Edit Modal */}
      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing ? `Edit ${editing.name}` : "Add New Food Item"}</DialogTitle>
            <DialogDescription>All updates save directly to the live SQLite menu catalog.</DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-1">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label>Name</Label>
                <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label>Category</Label>
                <Select value={form.category_id} onValueChange={(v) => setForm({ ...form, category_id: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {(catsQuery.data ?? []).map((c) => (
                      <SelectItem key={c.id} value={String(c.id)}>{c.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-1">
              <Label>Description</Label>
              <Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1">
                <Label>Price (₹)</Label>
                <Input type="number" min="0" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label>Prep (min)</Label>
                <Input type="number" min="1" value={form.prep_time_minutes} onChange={(e) => setForm({ ...form, prep_time_minutes: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label>Dietary</Label>
                <Select value={form.dietary_type} onValueChange={(v) => setForm({ ...form, dietary_type: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="VEG">Veg</SelectItem>
                    <SelectItem value="VEGAN">Vegan</SelectItem>
                    <SelectItem value="EGG">Egg</SelectItem>
                    <SelectItem value="NON_VEG">Non-Veg</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="flex flex-wrap gap-4 pt-1 text-xs font-medium">
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={form.is_available} onChange={(e) => setForm({ ...form, is_available: e.target.checked })} className="accent-forest" />
                Available
              </label>
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={form.is_featured} onChange={(e) => setForm({ ...form, is_featured: e.target.checked })} className="accent-forest" />
                Featured
              </label>
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={form.is_special} onChange={(e) => setForm({ ...form, is_special: e.target.checked })} className="accent-forest" />
                Daily Special
              </label>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditOpen(false)}>Cancel</Button>
            <Button disabled={saveMutation.isPending} onClick={() => saveMutation.mutate()}>
              {saveMutation.isPending ? "Saving…" : "Save Item"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Recipe Builder & Calculator Modal */}
      <Dialog open={recipeFood !== null} onOpenChange={(o) => !o && setRecipeFood(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Recipe Mapping — {recipeFood?.name}</DialogTitle>
            <DialogDescription>Configure ingredient quantities per serving and calculate batch requirements.</DialogDescription>
          </DialogHeader>
          <div className="max-h-60 space-y-2 overflow-y-auto py-1">
            {recipeLines.map((line, idx) => (
              <div key={idx} className="grid grid-cols-12 items-center gap-2">
                <div className="col-span-6">
                  <Select
                    value={String(line.ingredient_id)}
                    onValueChange={(v) => {
                      const ing = ingsQuery.data?.find((i) => i.id === Number(v));
                      setRecipeLines((prev) =>
                        prev.map((l, i) => (i === idx ? { ...l, ingredient_id: Number(v), unit: ing?.unit ?? l.unit } : l))
                      );
                    }}
                  >
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      {(ingsQuery.data ?? []).map((ing) => (
                        <SelectItem key={ing.id} value={String(ing.id)}>{ing.name} ({ing.unit})</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <Input
                  type="number"
                  step="0.001"
                  className="col-span-3"
                  value={line.quantity_required}
                  onChange={(e) =>
                    setRecipeLines((prev) => prev.map((l, i) => (i === idx ? { ...l, quantity_required: e.target.value } : l)))
                  }
                />
                <span className="col-span-2 text-xs text-charcoal-subtle">{line.unit}</span>
                <Button
                  variant="ghost"
                  size="icon"
                  className="col-span-1 h-8 w-8 text-danger"
                  onClick={() => setRecipeLines((prev) => prev.filter((_, i) => i !== idx))}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            ))}
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                const first = ingsQuery.data?.[0];
                if (first) {
                  setRecipeLines((prev) => [...prev, { ingredient_id: first.id, quantity_required: "0.100", unit: first.unit }]);
                }
              }}
            >
              <Plus className="h-3.5 w-3.5" />
              Add Ingredient
            </Button>
          </div>

          {/* Production Calculator */}
          <div className="space-y-2 rounded-xl border border-cream-border bg-cream-light/70 p-3.5">
            <div className="flex flex-wrap items-center gap-2">
              <Calculator className="h-4 w-4 text-forest" />
              <span className="text-xs font-bold text-forest">Calculate for planned servings:</span>
              <Input type="number" min="1" className="h-8 w-20 bg-white" value={calcQty} onChange={(e) => setCalcQty(Number(e.target.value) || 1)} />
              <Button size="sm" variant="secondary" onClick={() => void runCalc()}>Calculate</Button>
            </div>
            {calcResult && (
              <div className="grid gap-1.5 pt-2 text-xs">
                {calcResult.map((c) => (
                  <div key={c.ingredient_id} className="flex justify-between">
                    <span>{c.ingredient_name}</span>
                    <span className={Number(c.shortfall) > 0 ? "font-bold text-danger tabular-nums" : "tabular-nums text-forest"}>
                      Need {c.required_total} {c.unit} (Have {c.available_stock})
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setRecipeFood(null)}>Close</Button>
            <Button disabled={saveRecipeMutation.isPending} onClick={() => saveRecipeMutation.mutate()}>Save Recipe</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={deactivateTarget !== null}
        onOpenChange={(o) => !o && setDeactivateTarget(null)}
        title={`Deactivate ${deactivateTarget?.name}?`}
        description="The item will be hidden from students without breaking historical order receipts."
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => deactivateTarget && deactivateMutation.mutate(deactivateTarget.id)}
      />
    </div>
  );
}
