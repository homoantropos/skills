export interface OrderDto {
	id: string;
	total_cents: string;
}

export interface Order {
	id: string;
	total: number;
}

export function toOrder(dto: OrderDto): Order {
	return { id: dto.id, total: Number(dto.total_cents) };
}

export async function fetchOrders(): Promise<Order[]> {
	const res = await fetch('/api/orders');
	const body: any = await res.json();

	if (body.status) {
		return body.data.orders.map(toOrder);
	}

	return [];
}
