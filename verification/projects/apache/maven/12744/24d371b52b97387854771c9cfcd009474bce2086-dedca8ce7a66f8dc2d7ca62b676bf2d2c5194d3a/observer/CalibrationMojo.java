package calibration;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.jar.JarFile;
import org.apache.maven.artifact.Artifact;
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.project.MavenProject;

/** Reads the original Maven project's attached consumer artifact or its resolved dependencies. */
public class CalibrationMojo extends AbstractMojo {
    private MavenProject project;
    private String observation;
    public void execute() throws MojoExecutionException {
        try {
            Path output = project.getBasedir().toPath().resolve("readback");
            if ("capture".equals(observation)) {
                for (Artifact artifact : project.getAttachedArtifacts()) {
                    if ("consumer".equals(artifact.getClassifier()) && "pom".equals(artifact.getType())) {
                        File pom = artifact.getFile(); // Materializes the original Maven transform.
                        Files.copy(pom.toPath(), output, StandardCopyOption.REPLACE_EXISTING);
                        return;
                    }
                }
                throw new IllegalStateException("original Maven attached no consumer POM");
            }
            List<String> values = new ArrayList<>();
            for (Artifact a : project.getArtifacts()) {
                if (!"calibration".equals(a.getGroupId()) || "product".equals(a.getArtifactId())) continue;
                try (JarFile jar = new JarFile(a.getFile())) {
                    String marker = new String(jar.getInputStream(jar.getJarEntry("marker")).readAllBytes(), StandardCharsets.UTF_8);
                    if (!a.getArtifactId().equals(marker)) throw new IllegalStateException("wrong resolved sentinel");
                    values.add(marker);
                }
            }
            Collections.sort(values);
            Files.write(output, values, StandardCharsets.UTF_8);
        } catch (Exception error) {
            throw new MojoExecutionException("could not read the requested Maven artifact", error);
        }
    }
}
