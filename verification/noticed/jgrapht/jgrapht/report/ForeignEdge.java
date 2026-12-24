import java.util.List;
import org.jgrapht.GraphPath;
import org.jgrapht.alg.interfaces.KShortestPathAlgorithm;
import org.jgrapht.alg.shortestpath.BhandariKDisjointShortestPaths;
import org.jgrapht.alg.shortestpath.SuurballeKDisjointShortestPaths;
import org.jgrapht.graph.DefaultWeightedEdge;
import org.jgrapht.graph.SimpleDirectedWeightedGraph;

public class ForeignEdge {
    public static void main(String[] args) {
        var graph = new SimpleDirectedWeightedGraph<Integer, DefaultWeightedEdge>(DefaultWeightedEdge.class);
        for (int i = 1; i <= 8; i++) {
            graph.addVertex(i);
        }
        int[][] edges = {{1, 3, 1}, {1, 4, 1}, {1, 5, 1}, {6, 2, 1}, {7, 2, 1}, {8, 2, 1}, {3, 6, 2}, {3, 7, 1}, {4, 7, 6}, {4, 6, 5}, {5, 7, 3}, {5, 8, 6}};
        for (int[] edge : edges) {
            graph.setEdgeWeight(graph.addEdge(edge[0], edge[1]), edge[2]);
        }
        List<KShortestPathAlgorithm<Integer, DefaultWeightedEdge>> algorithms =
                List.of(new SuurballeKDisjointShortestPaths<>(graph), new BhandariKDisjointShortestPaths<>(graph));
        for (var algorithm : algorithms) {
            for (GraphPath<Integer, DefaultWeightedEdge> path : algorithm.getPaths(1, 2, 3)) {
                for (DefaultWeightedEdge edge : path.getEdgeList()) {
                    if (!graph.containsEdge(edge)) {
                        System.out.println(algorithm.getClass().getSimpleName() + ": " + path + " has the edge " + edge + ", which is not in the graph");
                    }
                }
            }
        }
    }
}
