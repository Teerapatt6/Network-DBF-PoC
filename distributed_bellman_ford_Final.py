class Node:
    INFINITY = 999
    MAX_HOP_COUNT = 16
    
    def __init__(self, name, use_split_horizon=True, use_poison_reverse=True):
        self.name = name
        self.neighbors = {}
        self.distance_table = {name: (0, name, 0)}
        self.inbox = []
        
        self.use_split_horizon = use_split_horizon
        self.use_poison_reverse = use_poison_reverse
        
        self.update_history = []
    
    def add_neighbor(self, neighbor_name, cost):
        self.neighbors[neighbor_name] = cost
        self.distance_table[neighbor_name] = (cost, neighbor_name, 1)
    
    def remove_neighbor(self, neighbor_name):
        if neighbor_name in self.neighbors:
            del self.neighbors[neighbor_name]
            
            destinations_to_update = []
            for dest, (dist, next_hop, hops) in self.distance_table.items():
                if next_hop == neighbor_name:
                    destinations_to_update.append(dest)
            
            for dest in destinations_to_update:
                if dest != neighbor_name:
                    self.distance_table[dest] = (self.INFINITY, None, self.MAX_HOP_COUNT)
                else:
                    del self.distance_table[dest]
    
    def update_neighbor_cost(self, neighbor_name, new_cost):
        if neighbor_name in self.neighbors:
            old_cost = self.neighbors[neighbor_name]
            self.neighbors[neighbor_name] = new_cost
            
            if neighbor_name in self.distance_table:
                self.distance_table[neighbor_name] = (new_cost, neighbor_name, 1)
            
            for dest, (dist, next_hop, hops) in list(self.distance_table.items()):
                if next_hop == neighbor_name and dest != neighbor_name:
                    old_neighbor_dist = dist - old_cost
                    new_distance = new_cost + old_neighbor_dist
                    self.distance_table[dest] = (new_distance, next_hop, hops)
    
    def send_distance_vector(self, target_neighbor=None):
        dv = {}
        
        for dest, (dist, next_hop, hops) in self.distance_table.items():
            should_advertise = True
            advertised_distance = dist
            advertised_hops = hops
            
            if target_neighbor:
                if self.use_split_horizon and next_hop == target_neighbor:
                    if self.use_poison_reverse:
                        advertised_distance = self.INFINITY
                        advertised_hops = self.MAX_HOP_COUNT
                    else:
                        should_advertise = False
            
            if should_advertise:
                if advertised_distance >= self.INFINITY:
                    advertised_distance = self.INFINITY
                    advertised_hops = self.MAX_HOP_COUNT
                
                dv[dest] = (advertised_distance, advertised_hops)
        
        return dv
    
    def receive_message(self, sender_name, distance_vector):
        self.inbox.append((sender_name, distance_vector))
    
    def _detect_loop(self, destination, proposed_next_hop, visited=None):
        if visited is None:
            visited = set()
        
        if proposed_next_hop == self.name:
            return True
        
        if proposed_next_hop in visited:
            return True
        
        return False
    
    def update_distance_table(self):
        changed = False
        changes_in_this_round = []
        
        for sender_name, received_dv in self.inbox:
            if sender_name not in self.neighbors:
                continue
            
            cost_to_neighbor = self.neighbors[sender_name]
            
            for destination, (neighbor_distance, neighbor_hops) in received_dv.items():
                if destination == self.name:
                    continue
                
                new_distance = cost_to_neighbor + neighbor_distance
                new_hop_count = neighbor_hops + 1
                
                if new_distance >= self.INFINITY or new_hop_count > self.MAX_HOP_COUNT:
                    new_distance = self.INFINITY
                    new_hop_count = self.MAX_HOP_COUNT
                
                if self._detect_loop(destination, sender_name):
                    continue
                
                should_update = False
                
                if destination not in self.distance_table:
                    if new_distance < self.INFINITY:
                        should_update = True
                else:
                    current_distance, current_next_hop, current_hops = self.distance_table[destination]
                    
                    if new_distance < current_distance:
                        should_update = True
                    
                    elif sender_name == current_next_hop:
                        if new_distance != current_distance or new_hop_count != current_hops:
                            should_update = True
                
                if should_update:
                    old_value = self.distance_table.get(destination, (None, None, None))
                    self.distance_table[destination] = (new_distance, sender_name, new_hop_count)
                    changes_in_this_round.append((destination, old_value, (new_distance, sender_name, new_hop_count)))
                    changed = True
        
        if changes_in_this_round:
            self.update_history.append(changes_in_this_round)
        
        self.inbox = []
        
        return changed
    
    def print_distance_table(self, show_unreachable=False):
        print(f"\n=== Distance Table ของ Node {self.name} ===")
        print(f"{'Destination':<15} {'Distance':<12} {'Next Hop':<12} {'Hop Count':<10}")
        print("-" * 55)
        
        for dest in sorted(self.distance_table.keys()):
            distance, next_hop, hop_count = self.distance_table[dest]
            
            if not show_unreachable and distance >= self.INFINITY:
                continue
            
            dist_str = "INFINITY" if distance >= self.INFINITY else str(distance)
            next_hop_str = "N/A" if next_hop is None else next_hop
            
            print(f"{dest:<15} {dist_str:<12} {next_hop_str:<12} {hop_count:<10}")
    
    def print_config(self):
        print(f"\nNode {self.name} Configuration:")
        print(f"  - Split Horizon: {'ON' if self.use_split_horizon else 'OFF'}")
        print(f"  - Poison Reverse: {'ON' if self.use_poison_reverse else 'OFF'}")
        print(f"  - Max Distance (INFINITY): {self.INFINITY}")
        print(f"  - Max Hop Count: {self.MAX_HOP_COUNT}")


class Network:
    
    def __init__(self, use_split_horizon=True, use_poison_reverse=True):
        self.nodes = {}
        self.use_split_horizon = use_split_horizon
        self.use_poison_reverse = use_poison_reverse
        self.iteration_count = 0
    
    def add_node(self, node_name):
        if node_name not in self.nodes:
            self.nodes[node_name] = Node(
                node_name, 
                use_split_horizon=self.use_split_horizon,
                use_poison_reverse=self.use_poison_reverse
            )
    
    def add_edge(self, node1, node2, cost):
        self.add_node(node1)
        self.add_node(node2)
        self.nodes[node1].add_neighbor(node2, cost)
        self.nodes[node2].add_neighbor(node1, cost)
    
    def remove_edge(self, node1, node2):
        if node1 in self.nodes:
            self.nodes[node1].remove_neighbor(node2)
        if node2 in self.nodes:
            self.nodes[node2].remove_neighbor(node1)
    
    def update_edge_cost(self, node1, node2, new_cost):
        if node1 in self.nodes:
            self.nodes[node1].update_neighbor_cost(node2, new_cost)
        if node2 in self.nodes:
            self.nodes[node2].update_neighbor_cost(node1, new_cost)
    
    def run_iteration(self):
        for node in self.nodes.values():
            for neighbor_name in node.neighbors.keys():
                dv = node.send_distance_vector(target_neighbor=neighbor_name)
                neighbor_node = self.nodes[neighbor_name]
                neighbor_node.receive_message(node.name, dv)
        
        any_changed = False
        for node in self.nodes.values():
            if node.update_distance_table():
                any_changed = True
        
        self.iteration_count += 1
        return any_changed
    
    def run_until_convergence(self, max_iterations=100, verbose=True):
        if verbose:
            print("\n" + "="*60)
            print("เริ่มต้นการคำนวณ Distributed Bellman-Ford Algorithm")
            print(f"กลไกป้องกัน: Split Horizon={'ON' if self.use_split_horizon else 'OFF'}, "
                  f"Poison Reverse={'ON' if self.use_poison_reverse else 'OFF'}")
            print("="*60)
        
        iteration = 0
        while iteration < max_iterations:
            iteration += 1
            if verbose:
                print(f"\n--- รอบที่ {iteration} ---")
            
            changed = self.run_iteration()
            
            if not changed:
                if verbose:
                    print(f"\n✓ ระบบ Converge แล้วที่รอบที่ {iteration}")
                break
            else:
                if verbose:
                    print(f"มีการอัปเดตตารางระยะทาง กำลังทำรอบถัดไป...")
        
        if iteration >= max_iterations:
            if verbose:
                print(f"\n⚠ ถึงจำนวนรอบสูงสุด ({max_iterations})")
        
        return iteration
    
    def print_all_tables(self, show_unreachable=False):
        print("\n" + "="*60)
        print("ตารางระยะทางสุดท้ายของทุก Node")
        print("="*60)
        for node_name in sorted(self.nodes.keys()):
            self.nodes[node_name].print_distance_table(show_unreachable=show_unreachable)
    
    def print_network_topology(self):
        print("\n" + "="*60)
        print("โครงสร้างเครือข่าย (Network Topology)")
        print("="*60)
        for node_name in sorted(self.nodes.keys()):
            node = self.nodes[node_name]
            if node.neighbors:
                neighbors_str = ", ".join([f"{n}(cost={c})" for n, c in sorted(node.neighbors.items())])
                print(f"Node {node_name}: เชื่อมต่อกับ {neighbors_str}")
            else:
                print(f"Node {node_name}: ไม่มีการเชื่อมต่อ (isolated)")


def demo_basic():
    print("\n" + "="*70)
    print("DEMO 1: การทำงานพื้นฐานพร้อมกลไก Split Horizon และ Poison Reverse")
    print("="*70)
    
    network = Network(use_split_horizon=True, use_poison_reverse=True)
    
    network.add_edge('A', 'B', 2)
    network.add_edge('B', 'C', 3)
    network.add_edge('A', 'D', 1)
    network.add_edge('D', 'E', 2)
    network.add_edge('C', 'E', 1)
    
    network.print_network_topology()
    
    iterations = network.run_until_convergence()
    network.print_all_tables()
    
    print(f"\nจำนวนรอบที่ใช้: {iterations}")


def demo_link_failure():
    print("\n" + "="*70)
    print("DEMO 2: การจัดการ Link Failure (Count-to-Infinity Problem)")
    print("="*70)
    
    for use_protection in [False, True]:
        print("\n" + "="*70)
        if use_protection:
            print("กรณี: เปิดใช้ Split Horizon และ Poison Reverse")
        else:
            print("กรณี: ปิดกลไกป้องกัน (แสดงปัญหา Count-to-Infinity)")
        print("="*70)
        
        network = Network(use_split_horizon=use_protection, use_poison_reverse=use_protection)
        
        network.add_edge('A', 'B', 1)
        network.add_edge('B', 'C', 1)
        network.add_edge('C', 'D', 1)
        
        print("\nโครงสร้างเริ่มต้น: A -- B -- C -- D")
        
        iterations = network.run_until_convergence(verbose=False)
        print(f"\nConverge ครั้งแรกใช้ {iterations} รอบ")
        network.print_all_tables()
        
        print("\n" + "-"*70)
        print("เหตุการณ์: Link ระหว่าง C และ D ขาด!")
        print("-"*70)
        
        network.remove_edge('C', 'D')
        
        iterations = network.run_until_convergence(max_iterations=50, verbose=False)
        print(f"\nConverge หลัง Link Failure ใช้ {iterations} รอบ")
        network.print_all_tables(show_unreachable=True)
        
        if use_protection:
            print("\n✓ ด้วยกลไกป้องกัน ระบบ Converge เร็วและถูกต้อง")
        else:
            print("\n⚠ ไม่มีกลไกป้องกัน อาจเกิด Count-to-Infinity (ใช้เวลานานกว่า)")


def demo_cost_change():
    print("\n" + "="*70)
    print("DEMO 3: การจัดการเมื่อ Link Cost เปลี่ยนแปลง")
    print("="*70)
    
    network = Network(use_split_horizon=True, use_poison_reverse=True)
    
    network.add_edge('A', 'B', 1)
    network.add_edge('B', 'C', 1)
    network.add_edge('A', 'C', 10)
    
    network.print_network_topology()
    
    print("\nคำนวณเส้นทางเริ่มต้น...")
    network.run_until_convergence(verbose=False)
    network.print_all_tables()
    
    print("\n" + "-"*70)
    print("เหตุการณ์: Cost ของ Link A-B เพิ่มขึ้นจาก 1 เป็น 50")
    print("-"*70)
    
    network.update_edge_cost('A', 'B', 50)
    
    print("\nคำนวณเส้นทางใหม่...")
    iterations = network.run_until_convergence(verbose=False)
    print(f"Converge ใช้ {iterations} รอบ")
    network.print_all_tables()
    
    print("\n✓ ระบบเลือกใช้เส้นทาง A → C โดยตรง เพราะถูกกว่า A → B → C")


if __name__ == "__main__":
    demo_basic()
    demo_link_failure()
    demo_cost_change()