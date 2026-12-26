export function product(id: number) {
    return fetch(`/api/products/${id}`);
}
