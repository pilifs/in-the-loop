import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

import org.springframework.batch.core.annotation.OnSkipInProcess;
import org.springframework.batch.core.annotation.OnSkipInRead;
import org.springframework.batch.core.annotation.OnSkipInWrite;
import org.springframework.batch.core.job.JobExecution;
import org.springframework.batch.core.job.JobInstance;
import org.springframework.batch.core.job.parameters.JobParameters;
import org.springframework.batch.core.repository.support.ResourcelessJobRepository;
import org.springframework.batch.core.step.StepExecution;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.infrastructure.item.ItemReader;

public class PublicCaller {
    private final List<String> events = new ArrayList<>();

    public class All {
        @OnSkipInRead public void read(Throwable t) { events.add("read(" + t.getMessage() + ")"); }
        @OnSkipInProcess public void process(String item, Throwable t) {
            events.add("process(" + item + "," + t.getMessage() + ")");
        }
        @OnSkipInWrite public void write(String item, Throwable t) {
            events.add("write(" + item + "," + t.getMessage() + ")");
        }
    }

    public class Read {
        @OnSkipInRead public void read(Throwable t) { events.add("read(" + t.getMessage() + ")"); }
    }

    public class Process {
        @OnSkipInProcess public void process(String item, Throwable t) {
            events.add("process(" + item + "," + t.getMessage() + ")");
        }
    }

    public class Write {
        @OnSkipInWrite public void write(String item, Throwable t) {
            events.add("write(" + item + "," + t.getMessage() + ")");
        }
    }

    private String run(String test) throws Exception {
        Object listener = switch (test) {
            case "read" -> new Read();
            case "process" -> new Process();
            case "write" -> new Write();
            default -> new All();
        };
        List<String> input = switch (test) {
            case "reverse" -> List.of("W", "P", "R");
            case "ordinary" -> List.of("A", "B");
            default -> List.of("R", "P", "W");
        };
        Iterator<String> tokens = input.iterator();
        List<String> written = new ArrayList<>();
        ItemReader<String> reader = () -> {
            if (!tokens.hasNext()) return null;
            String item = tokens.next();
            if ("R".equals(item)) throw new IllegalStateException(item);
            return item;
        };
        var step = new StepBuilder("step", new ResourcelessJobRepository())
                .<String, String>chunk(1)
                .reader(reader)
                .processor(item -> {
                    if ("P".equals(item)) throw new IllegalStateException(item);
                    return item;
                })
                .writer(chunk -> {
                    if (chunk.getItems().contains("W")) throw new IllegalStateException("W");
                    written.addAll(chunk.getItems());
                })
                .faultTolerant().skip(IllegalStateException.class).listener(listener).build();
        var job = new JobExecution(1L, new JobInstance(1L, "job"), new JobParameters());
        var execution = new StepExecution(1L, "step", job);
        step.execute(execution);
        return execution.getExitStatus().getExitCode() + " skips=" + execution.getSkipCount()
                + " (" + execution.getReadSkipCount() + "," + execution.getProcessSkipCount()
                + "," + execution.getWriteSkipCount() + ") written=" + written + " events=" + events;
    }

    public static String observe(String[] args) throws Exception {
        if (!args[0].equals("alone")) return new PublicCaller().run(args[0]);
        return "R=" + new PublicCaller().run("read") + " / P=" + new PublicCaller().run("process")
                + " / W=" + new PublicCaller().run("write");
    }
}
